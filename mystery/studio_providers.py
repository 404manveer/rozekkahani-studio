"""All free AI providers behind one door: ask(provider, system, user) -> Reply.

Bounded retries with growing, random pauses; cooldowns and a small daily allowance that are remembered between runs.
The studio shares its keys with the live channel, so its own allowance is far below the providers' free limits."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import os
import random
import re
import time

from . import studio_run as net
from . import studio_rules as R
from .story_studio import AuthFailed, BadConfig, Hold, Malformed, Outage, Quota, Refusal, Unavailable
from .studio_store import PACIFIC

WRITERS = ("gemini", "groq", "cloudflare")            # Claude is kept for reviews (the owner's coding allowance)
REVIEWERS = ("claude", "groq", "cloudflare")
NEEDS = {"gemini": ("GEMINI_API_KEY",), "groq": ("GROQ_API_KEY",), "claude": ("CLAUDE_CODE_OAUTH_TOKEN",),
         "cloudflare": ("CF_ACCOUNT_ID", "CF_API_TOKEN")}
MODELS = {"gemini": ["gemini-3.5-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"],
          "groq": ["openai/gpt-oss-120b"], "claude": ["sonnet"],
          "cloudflare": ["@cf/meta/llama-3.3-70b-instruct-fp8-fast"]}
# Per day of the provider, for the studio alone. Cloudflare's 10,000 free neurons also draw the morning pictures (5:05 AM India
# time is still the same UTC day), and Gemini also writes the live stories.
BUDGET = {"gemini": {"calls": 40}, "groq": {"calls": 60, "tokens": 120000},
          "cloudflare": {"calls": 30, "neurons": 2500}, "claude": {"calls": 8}}
MINUTE_TOKENS = {"groq": 7600}                        # free limit 8,000 a minute, question and answer together
NEURONS = (26668 / 1e6, 204805 / 1e6)                 # per input and output token of the Llama model
TRIES, BASE, LONGEST = 3, 4.0, 60.0
SAFETY_STOPS = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION"}
NO = re.compile(r"^\W*(i(’|'| a)?m sorry|i can(no|’|')t (help|assist|provide|create|write|comply)|i(’|')m unable to|मैं .{0,40}(मदद|सहायता) नहीं)", re.I)


class TooLong(Quota):
    """The question and its answer can never fit into the provider's limit. Waiting does not help, another question does."""


class Spent(Hold):
    """One story has used up its own share of the free allowances. A person decides whether it is worth more."""


@dataclass(frozen=True)
class Reply:
    data: dict
    provider: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0.0


def tokens(text):
    "rough and on the high side: Hindi letters cost much more than English ones"
    hindi = len(re.findall(r"[\u0900-\u097F]", text))
    return int(hindi / 1.8 + (len(text) - hindi) / 3.5) + 1


def family(provider, model):
    "models that are really the same brain, whoever hosts them"
    low = (model or "").lower()
    for name in ("gpt-oss", "llama", "gemini", "claude", "sonnet", "opus", "haiku"):
        if name in low:
            return "claude" if name in ("sonnet", "opus", "haiku") else name
    return provider


def read_json(text):
    "one JSON object, also when it stands between other words"
    text = re.sub(r"^```(?:json)?|```$", "", (text or "").strip(), flags=re.M).strip()
    for piece in (text, text[text.find("{"):text.rfind("}") + 1]):
        try:
            data = json.loads(piece)
        except ValueError:
            continue
        if isinstance(data, list) and len(data) == 1:
            data = data[0]
        if isinstance(data, dict):
            return data
    if NO.search(text):
        raise Refusal("the provider declined")
    raise Malformed("no usable JSON")


def next_reset(provider, now):
    "when a daily free allowance comes back: Gemini at midnight Pacific time (summer and winter), the others at midnight UTC"
    here = datetime.fromtimestamp(now, PACIFIC if provider == "gemini" else timezone.utc)
    return datetime(here.year, here.month, here.day, 0, 5, tzinfo=here.tzinfo).__add__(timedelta(days=1)).timestamp()


def cost(provider, tokens_in, tokens_out):
    "Cloudflare neurons. An answer token costs almost eight times as much as a question token"
    return tokens_in * NEURONS[0] + tokens_out * NEURONS[1] if provider == "cloudflare" else 0


class Providers:
    def __init__(self, store, *, clock=time.time, sleep=time.sleep, rnd=random.random, seconds=None, log=print):
        self.store, self.clock, self.sleep, self.rnd, self.log = store, clock, sleep, rnd, log
        self.deadline = clock() + float(seconds or os.getenv("STUDIO_RUN_SECONDS") or 1080)
        self.recent, self.trouble = [], []
        self.spending = None                               # the counter of the story that is worked on now, see story()
        self.before = lambda: None                         # called before every question: does this job still hold its lock?
        self.budget = {k: dict(v) for k, v in BUDGET.items()}
        for name, extra in json.loads(os.getenv("STUDIO_BUDGETS") or "{}").items():
            self.budget[name].update(extra)

    # ---- the share of one story ----
    def story(self, s):
        "from now on every question is also counted for this story"
        self.spending = s.setdefault("spent", dict(calls=0, tokens=0, neurons=0, claude=0)) if s is not None else None
        self.share = 1 + .5 * (s or {}).get("more_budget", 0)

    def _story_pays(self, provider, tokens_in, tokens_out):
        "books the most that this question can cost for the story"
        have = self.spending
        if have is None:
            return
        wants = dict(calls=1, tokens=tokens_in + tokens_out, neurons=cost(provider, tokens_in, tokens_out))
        for name, more in wants.items():
            most = R.RULES["story_budget"][name] * self.share
            if have[name] + more > most:
                raise Spent(f"this story has used its share of the free allowances ({name}: {round(have[name])} of {round(most)}). It is saved. /storyretry allows half as much again, /storyregenerate starts another idea")
        for name, more in wants.items():
            have[name] += more
        have["claude"] += provider == "claude"

    # ---- who can work now ----
    def configured(self, provider):
        return all(os.getenv(k) for k in NEEDS[provider])

    def models(self, provider):
        first = os.getenv("STUDIO_GEMINI_MODEL") if provider == "gemini" else None
        return list(dict.fromkeys(([first] if first else []) + MODELS[provider]))

    def why_not(self, provider):
        "'' when the provider may be asked now, else the honest reason"
        if not self.configured(provider):
            return "no key"
        if provider == "claude":
            state = net.usage_state()["state"]
            if state != "ok":
                return {"over": "usage protection", "stale": "usage reading too old", "missing": "no usage reading"}[state]
            if self.spending and self.spending["claude"] >= R.RULES["story_budget"]["claude"] * self.share:
                return "this story has used its share of Claude"
        if self.spent(provider):
            return "studio allowance for today used up"
        if all(self.store.cooling(f"{provider}/{m}", self.clock()) or self.store.cooling(provider, self.clock())
               for m in self.models(provider)):
            return "cooling down"
        return ""

    def spent(self, provider):
        used, cap = self.store.usage(provider, self.clock()), self.budget[provider]
        return used["calls"] >= cap.get("calls", 1e9) or used["tokens_in"] + used["tokens_out"] >= cap.get("tokens", 1e12) or used["neurons"] >= cap.get("neurons", 1e12)

    @staticmethod
    def too_long(provider, question, room):
        "'' when question and answer fit into the provider's limit, else the numbers. Known before anything is sent"
        need, most = tokens(question) + room, MINUTE_TOKENS.get(provider)
        return f"needs about {need} tokens, the free limit allows {most} a minute" if most and need > most else ""

    # ---- one question ----
    def ask(self, provider, system, user, *, room=4000, warmth=0.9, schema=None):
        """room = most tokens the answer may need. Raises Unavailable (try somebody else or later),
        AuthFailed / BadConfig (a person must look) or Refusal (stop)."""
        reason = self.why_not(provider)
        if reason:
            raise Quota(f"{provider}: {reason}", daily="today" in reason)
        long = self.too_long(provider, system + user, room)
        if long:
            raise TooLong(f"{provider}: {long}")
        asked = tokens(system + user)
        need = asked + room
        last = Outage(f"{provider}: no model answered")
        for model in self.models(provider):
            name = f"{provider}/{model}"
            if self.store.cooling(name, self.clock()):
                continue
            for n in range(TRIES):
                self._pace(provider, need)
                self.before()
                began, booked = self.clock(), (asked, room)
                if not self.store.reserve(provider, began, self.budget[provider], *booked, cost(provider, *booked)):
                    raise Quota(f"{provider}: studio allowance for today used up", daily=True)
                try:
                    self._story_pays(provider, *booked)
                except Spent:
                    self._settle(provider, began, booked, (0, 0), whole=False)
                    raise
                try:
                    text, seen, spent = self._send(provider, model, system, user, room, max(.2, warmth - .3 * n), schema)
                    self._settle(provider, began, booked, spent)
                    booked = None                          # settled: nothing below may change the count again
                    data = read_json(text)
                    if data.get("refusal"):
                        raise Refusal(f"{provider} declined")
                    return Reply(data, provider, seen or model, *spent, round(self.clock() - began, 1))
                except Refusal:
                    self._note(name, "refusal", "declined for safety")
                    raise
                except AuthFailed as exc:
                    self._settle(provider, began, booked, (0, 0))
                    self._note(name, "auth", exc)
                    self.store.cool(provider, self.clock() + 6 * 3600, "login or permission problem")
                    raise
                except BadConfig as exc:                      # e.g. a model that no longer exists: the next model may work
                    self._settle(provider, began, booked, (0, 0))
                    self._note(name, "config", exc)
                    self.store.cool(name, self.clock() + 6 * 3600, "wrong model or request")
                    last = exc
                    break
                except Malformed as exc:
                    # a cut-off answer also costs allowance, so what was booked stays booked
                    self._note(name, "malformed", exc)
                    last = exc
                    if n >= 1:
                        break
                except Quota as exc:
                    self._settle(provider, began, booked, (0, 0))
                    self._note(name, "quota", exc)
                    last, wait = exc, exc.retry_after
                    if exc.daily or n == TRIES - 1 or (wait or 0) > LONGEST:
                        until = next_reset(provider, self.clock()) if exc.daily else self.clock() + max(wait or 0, 120)
                        self.store.cool(name, until, "daily free limit" if exc.daily else "rate limit")
                        break
                    self._rest(n, wait)
                except Unavailable as exc:
                    if "HTTP" in str(exc):                 # refused at the door. After a broken line nobody knows, so the full price stays booked
                        self._settle(provider, began, booked, (0, 0))
                    self._note(name, "outage", exc)
                    last = exc
                    if n == TRIES - 1:
                        self.store.cool(name, self.clock() + 600, "busy or unreachable")
                        break
                    self._rest(n)
        raise last

    def _rest(self, n, at_least=None):
        pause = min(LONGEST, max(BASE * 2 ** n * (1 + self.rnd()), (at_least or 0) + 1))
        if self.clock() + pause > self.deadline:
            raise Outage("time for this run is used up")
        self.sleep(pause)

    def _pace(self, provider, need):
        if self.clock() > self.deadline:
            raise Outage("time for this run is used up")
        cap = MINUTE_TOKENS.get(provider)
        while cap:
            now = self.clock()
            self.recent = [(p, t, k) for p, t, k in self.recent if now - t < 61]
            mine = [(t, k) for p, t, k in self.recent if p == provider]
            if sum(k for _, k in mine) + need <= cap:
                break
            self.sleep(max(1.0, 61 - (now - mine[0][0])))
        self.recent.append((provider, self.clock(), need))

    def _settle(self, provider, when, booked, used, whole=True):
        "replaces the booked maximum by what was really used, for the day and for the story. The call itself stays counted"
        if not booked:
            return
        less = (used[0] - booked[0], used[1] - booked[1])
        price = cost(provider, *used) - cost(provider, *booked)
        self.store.settle(provider, when, *less, price)
        if self.spending is not None and whole:
            self.spending["tokens"] = max(0, self.spending["tokens"] + sum(less))
            self.spending["neurons"] = max(0, round(self.spending["neurons"] + price, 1))

    def _note(self, name, kind, detail):
        self.trouble.append(dict(at=int(self.clock()), provider=name, kind=kind, detail=str(detail)[:120]))
        self.log("Provider trouble:", name, kind, str(detail)[:120])

    # ---- transports ----
    def _send(self, provider, model, system, user, room, warmth, schema):
        "-> (text, model that answered, (tokens in, tokens out))"
        guess = tokens(system + user)
        if provider == "gemini":
            if not re.fullmatch(r"gemini-[a-z0-9.-]+", model):
                raise BadConfig("wrong Gemini model name")
            got = net.post(net.GOOGLE.format(model), {"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                           {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"parts": [{"text": user}]}],
                            "generationConfig": {"responseMimeType": "application/json", "temperature": warmth,
                                                 "maxOutputTokens": max(room * 3, 16384)}})      # thinking counts too
            use = got.get("usageMetadata") or {}
            spent = (use.get("promptTokenCount") or guess,
                     (use.get("candidatesTokenCount") or 0) + (use.get("thoughtsTokenCount") or 0))
            if (got.get("promptFeedback") or {}).get("blockReason"):
                raise Refusal("Gemini blocked the question")
            first = (got.get("candidates") or [{}])[0]
            stop = first.get("finishReason")
            if stop in SAFETY_STOPS:
                raise Refusal("Gemini stopped: " + stop)
            text = "".join(p.get("text", "") for p in (first.get("content") or {}).get("parts", []) if not p.get("thought"))
            if stop != "STOP":
                raise Malformed("Gemini answer incomplete: " + str(stop))
            return text, got.get("modelVersion") or model, spent
        chat = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        if provider == "groq":
            got = net.post(net.GROQ, {}, dict(messages=chat, model=model, reasoning_effort="medium" if schema else "low", temperature=warmth,
                                              max_completion_tokens=room, response_format={"type": "json_object"}))
            use, choice = got.get("usage") or {}, got["choices"][0]
            spent = (use.get("prompt_tokens") or guess, use.get("completion_tokens") or 0)
            if choice.get("finish_reason") == "content_filter" or choice["message"].get("refusal"):
                raise Refusal("Groq declined")
            if choice.get("finish_reason") != "stop":
                raise Malformed("Groq answer incomplete")
            return choice["message"].get("content"), got.get("model") or model, spent
        if provider == "cloudflare":
            account = os.environ["CF_ACCOUNT_ID"]
            if not re.fullmatch("[a-fA-F0-9]{32}", account):
                raise BadConfig("wrong Cloudflare account id")
            shape = {"type": "json_schema", "json_schema": schema} if schema else {"type": "json_object"}
            got = net.post(net.CF.format(account), {"Authorization": "Bearer " + os.environ["CF_API_TOKEN"]},
                           dict(messages=chat, max_tokens=room, temperature=warmth, response_format=shape))
            if got.get("success") is not True:
                raise Outage("Cloudflare reported a failure")
            body = got["result"]
            text = body.get("response")
            use = body.get("usage") or {}
            text = json.dumps(text, ensure_ascii=False) if isinstance(text, (dict, list)) else text
            return text, model, (use.get("prompt_tokens") or guess, use.get("completion_tokens") or tokens(text or ""))
        got = net.claude_call(system + "\n\n" + user)
        use = got.get("usage") or {}
        into = sum(use.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        return got["result"], next(iter(got.get("modelUsage") or {}), model), (into or guess, use.get("output_tokens") or 0)
