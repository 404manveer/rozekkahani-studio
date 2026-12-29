const MODEL = "gemini-3.5-flash-lite";
const DAILY_CRON = "30 23 * * *";           // 5:00 AM India time: write the daily story and start making the video (takes about 70 min)
const DAILY_POST_UTC_MIN = 1 * 60 + 30;     // 7:00 AM India time: the morning reel is on the Page
const POST_LEAD_MS = 60 * 1000;             // publishing takes about a minute, so it starts at 6:59
const DAILY_RETRY_MS = 10 * 60 * 1000;      // Gemini busy at 5:00? Try again after 10 minutes, up to 5 times
const EVENING_CRON = "0 12 * * *";          // 5:30 PM India time: start making the evening mystery reel
const EVENING_POST_UTC_MIN = 13 * 60 + 30;  // 7:00 PM India time: post it
const AUTO_WAIT_MS = 5 * 60 * 1000;         // autopilot waits 5 minutes for you

// One genre per weekday (India time), so the Page gets variety automatically
const EMOTION = "Show the feelings through what people do and say, never announce them; one small object proves the love; hopeful at the end";
const GENRES = [
  { label: "Emotional: kindness", brief: "an emotional story about unexpected kindness between everyday people, where the helper had a quiet reason. " + EMOTION }, // Sunday
  { label: "Emotional: regret", brief: "an emotional story about a relationship and a regret (something left unsaid or undone) that one brave step can still repair. " + EMOTION }, // Monday
  { label: "Mystery", brief: "a light mystery or spooky story that is family-friendly (no gore, nothing too scary for kids)" }, // Tuesday
  { label: "Emotional: sacrifice", brief: "an emotional story about family or friendship and a small secret sacrifice that is discovered late. " + EMOTION }, // Wednesday
  { label: "Village / folk", brief: "an ORIGINAL story set in Indian village life with a folk-tale feel (not a retelling of any famous tale)" }, // Thursday
  { label: "Funny", brief: "a funny, light-hearted story with a clever twist at the end" },                                    // Friday
  { label: "Kids adventure", brief: "a kids' adventure story with animals, nature or gentle magic" },                         // Saturday
];

export default {
  async fetch(request, env, ctx) {
    if (request.method !== "POST") {
      return new Response("Dadi Ki Kahani bot is running ✅");
    }

    // GitHub tells us a video preview was sent (used for auto-posting)
    if (new URL(request.url).pathname === "/video-ready") {
      const want = [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(env.BOT_TOKEN)))].map(b => b.toString(16).padStart(2, "0")).join(""); if (request.headers.get("X-Studio-Secret") !== want) {
        return new Response("Forbidden", { status: 403 });
      }
      const ready = await request.json();
      if (ready.evening) { await onEveningReady(env, ready); return new Response("ok"); }
      const { id, run_id, msg_id } = ready;
      ctx.waitUntil(onVideoReady(env, id, run_id, msg_id));
      return new Response("ok");
    }
    if (request.headers.get("X-Telegram-Bot-Api-Secret-Token") !== env.WEBHOOK_SECRET) {
      return new Response("Forbidden", { status: 403 });
    }

    const update = await request.json();

    // 1) Button taps (Approve / Rewrite / Edit / Post / Reject)
    if (update.callback_query) {
      const cq = update.callback_query;
      if (String(cq.from.id) !== String(env.OWNER_CHAT_ID)) {
        await tg(env, "answerCallbackQuery", { callback_query_id: cq.id, text: "⛔ Private bot" });
        return new Response("ok");
      }
      ctx.waitUntil(handleButton(env, cq));
      return new Response("ok");
    }

    // 2) Normal text messages
    const msg = update.message;
    if (!msg?.text) return new Response("ok");

    const chatId = msg.chat.id;
    if (String(chatId) !== String(env.OWNER_CHAT_ID)) {
      await sendMessage(env, chatId, "⛔ This is a private bot.");
      return new Response("ok");
    }

    ctx.waitUntil(handleText(env, chatId, msg.text.trim()));
    return new Response("ok");
  },

  // 3) Daily automatic story (runs on the Cron Trigger set in Cloudflare)
  async scheduled(event, env, ctx) {
    if (event.cron === EVENING_CRON) {
      try {
        if ((await env.STORIES.get("evening")) !== "off") await startEvening(env, false);
      } catch (err) {
        console.log("Evening error:", err.message);
        await sendMessage(env, env.OWNER_CHAT_ID, "❌ The evening reel could not start: " + err.message);
      }
      return;
    }
    // Every-minute checker: auto-approve / auto-post anything waiting more than 5 minutes
    if (event.cron !== DAILY_CRON) {
      const again = await env.STORIES.get("daily_retry");
      if (again) {
        const { at, n } = JSON.parse(again);
        if (at <= Date.now()) { await env.STORIES.delete("daily_retry"); await dailyStory(env, n); }
      }
      await processPending(env);
      return;
    }
    await dailyStory(env, 1);
  },
};

/* ---------------- Text messages ---------------- */

async function handleText(env, chatId, text) {
  if (/^\/story[a-z]+(\s|$)/i.test(text)) return studioText(env, chatId, text);
  if (/^\/research[a-z]*(\s|$)/i.test(text)) return researchText(env, chatId, text);
  // Autopilot on/off: /autopilot on  |  /autopilot off  |  /autopilot
  const ap = text.match(/^\/autopilot(?:\s+(on|off))?\s*$/i);
  if (ap) {
    if (ap[1]) {
      const on = ap[1].toLowerCase() === "on";
      await env.STORIES.put("autopilot", on ? "on" : "off");
      if (!on) await env.STORIES.put("pending", "[]");
      return sendMessage(env, chatId, on
        ? "🤖 Autopilot ON\nIf you don't tap anything within 5 minutes, scripts are approved and videos are posted automatically."
        : "✋ Autopilot OFF\nNothing happens without your tap.");
    }
    return sendMessage(env, chatId, `🤖 Autopilot is ${(await autopilotOn(env)) ? "ON" : "OFF"}.\nSend /autopilot on or /autopilot off`);
  }

  // Evening mystery serial: /evening on | off | now | skip
  const ev = text.match(/^\/evening(?:\s+(on|off|now|skip))?\s*$/i);
  if (ev) {
    const a = (ev[1] || "").toLowerCase();
    if (a === "on" || a === "off") {
      await env.STORIES.put("evening", a);
      return sendMessage(env, chatId, a === "on"
        ? "🌙 Evening reels ON: made at 5:30 PM, posted at 7:00 PM."
        : "🌙 Evening reels OFF. The morning stories continue as before.");
    }
    if (a === "now" || a === "skip") {
      try { await startEvening(env, a === "skip"); }
      catch (err) { await sendMessage(env, chatId, "❌ The evening reel could not start: " + err.message); }
      return;
    }
    return sendMessage(env, chatId, `🌙 Evening reels are ${(await env.STORIES.get("evening")) === "off" ? "OFF" : "ON"}.\n/evening on | off\n/evening now → make today's part now\n/evening skip → drop this serial and start a new one`);
  }

  // Fresh story with no idea needed: /new  or  /new en
  const n = text.match(/^\/new(?:\s+(hi|en))?\s*$/i);
  if (n) {
    await env.STORIES.delete(`pending_edit:${chatId}`);
    await sendMessage(env, chatId, "💡 Finding a fresh idea and writing the story... (15–25 sec)");
    try {
      await autoStory(env, chatId, (n[1] || "hi").toLowerCase(), 1);
    } catch (err) {
      console.log("New story error:", err.message);
      await sendMessage(env, chatId, "❌ Error: " + err.message);
    }
    return;
  }

  // Story from your own idea: /hi <idea> or /en <idea>
  const m = text.match(/^\/(hi|en)\s+([\s\S]+)/i);
  if (m) {
    await env.STORIES.delete(`pending_edit:${chatId}`); // cancel any unfinished edit
    const lang = m[1].toLowerCase();
    const idea = m[2];

    await sendMessage(env, chatId, "✍️ Writing and polishing your story... (15–25 sec)");
    try {
      const draft = await writeScript(env, lang, idea);
      const script = await reviewScript(env, draft);
      const story = {
        id: Date.now().toString(36),
        lang, idea, script,
        source: "manual",
        status: "draft",
        createdAt: new Date().toISOString(),
      };
      await saveStory(env, story);
      await addHistory(env, titleOf(script), ideaOf(script) || idea);
      await showStory(env, chatId, story);
    } catch (err) {
      console.log("Write error:", err.message);
      await sendMessage(env, chatId, "❌ Error: " + err.message);
    }
    return;
  }

  // Waiting for an edit instruction?
  const pendingId = await env.STORIES.get(`pending_edit:${chatId}`);
  if (pendingId && !text.startsWith("/")) {
    await env.STORIES.delete(`pending_edit:${chatId}`);
    const story = await getStory(env, pendingId);
    if (!story) return sendMessage(env, chatId, "❌ Story not found.");

    await sendMessage(env, chatId, "✏️ Updating your story...");
    try {
      story.script = await editScript(env, story.script, text);
      story.status = "draft";
      await saveStory(env, story);
      await showStory(env, chatId, story);
    } catch (err) {
      console.log("Edit error:", err.message);
      await sendMessage(env, chatId, "❌ Error: " + err.message);
    }
    return;
  }

  return sendHelp(env, chatId);
}

/* ---------------- Automatic stories ---------------- */

async function dailyStory(env, attempt) {
  try {
    await autoStory(env, env.OWNER_CHAT_ID, "hi", 2, nextMorning(Date.now()));
  } catch (err) {
    console.log("Daily story error:", err.message);
    if (attempt < 6) {
      await env.STORIES.put("daily_retry", JSON.stringify({ at: Date.now() + DAILY_RETRY_MS, n: attempt + 1 }));
      if (attempt === 1) await sendMessage(env, env.OWNER_CHAT_ID, "⏳ The morning story could not be written yet (" + err.message.slice(0, 120) + "). I try again every 10 minutes.");
    } else await sendMessage(env, env.OWNER_CHAT_ID, "❌ Daily story failed 6 times: " + err.message);
  }
}

// the next 7:00 AM India time
function nextMorning(now) {
  const d = new Date(now);
  let at = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()) + DAILY_POST_UTC_MIN * 60 * 1000;
  while (at <= now) at += 24 * 60 * 60 * 1000;
  return at;
}

async function autoStory(env, chatId, lang, maxAttempts, postAt) {
  const genre = genreOfToday();
  const history = await getHistory(env);

  let script = "";
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const draft = await writeAutoScript(env, lang, genre, history);
    script = await reviewScript(env, draft);
    if (!isDuplicate(titleOf(script), history)) break;
    console.log("Duplicate title, trying again:", titleOf(script));
  }

  const story = {
    id: Date.now().toString(36),
    lang,
    idea: ideaOf(script) || genre.brief,
    script,
    source: "auto",
    postAt: postAt || null,      // daily story: when it must be on the Page
    genre: genre.label,
    status: "draft",
    createdAt: new Date().toISOString(),
  };
  await saveStory(env, story);
  await addHistory(env, titleOf(script), story.idea);

  await sendMessage(env, chatId, `🌅 New story ready! Genre: ${genre.label}\nRead it, then Approve, Rewrite or Edit.`);
  await showStory(env, chatId, story);
}

function genreOfToday() {
  // India time = UTC + 5:30
  const ist = new Date(Date.now() + 5.5 * 60 * 60 * 1000);
  return GENRES[ist.getUTCDay()];
}

/* ---------------- Story history (avoid repeats) ---------------- */

async function getHistory(env) {
  const raw = await env.STORIES.get("history");
  return raw ? JSON.parse(raw) : [];
}

async function addHistory(env, title, idea) {
  const history = await getHistory(env);
  history.push({ t: title, i: String(idea || "").slice(0, 160), d: new Date().toISOString().slice(0, 10) });
  await env.STORIES.put("history", JSON.stringify(history.slice(-300))); // keep the last 300
}

function normalise(s) {
  return String(s || "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
}

function isDuplicate(title, history) {
  const t = normalise(title);
  return !!t && history.some(h => normalise(h.t) === t);
}

/* ---------------- Button taps ---------------- */

async function handleButton(env, cq) {
  const chatId = cq.message.chat.id;
  if ((cq.data || "").startsWith("st:")) return studioButton(env, cq);
  if ((cq.data || "").startsWith("rs:")) return researchButton(env, cq);
  const [action, id, runId] = (cq.data || "").split(":");

  // Stop the loading spinner, and remove the buttons (prevents double taps)
  await tg(env, "answerCallbackQuery", { callback_query_id: cq.id });
  await tg(env, "editMessageReplyMarkup", {
    chat_id: chatId,
    message_id: cq.message.message_id,
    reply_markup: { inline_keyboard: [] },
  });

  const story = await getStory(env, id);
  if (!story) return sendMessage(env, chatId, "❌ Story not found.");

  // You acted on this story, so cancel any autopilot timer for it
  await removePending(env, id);

  if (action === "approve") return approveStory(env, chatId, story, false);

  if (action === "post") {
    if (!runId) return sendMessage(env, chatId, "❌ Missing video reference. Approve the story again.");
    return postStory(env, chatId, story, runId, false);
  }

  if (action === "reject") {
    story.status = "rejected";
    await saveStory(env, story);
    if (story.source === "evening") return sendMessage(env, chatId, `🗑️ Rejected: ${titleOf(story.script)}\nNothing will be posted. The same part comes again tomorrow. Send /evening skip for a new serial.`);
    return sendMessage(env, chatId,
      `🗑️ Rejected: ${titleOf(story.script)}\nNothing will be posted. Send /new for a fresh story anytime.`);
  }

  if (action === "rewrite") {
    await sendMessage(env, chatId, "🔄 Writing a fresh version...");
    try {
      const draft = story.source === "auto"
        ? await writeAutoScript(env, story.lang, genreByLabel(story.genre), await getHistory(env))
        : await writeScript(env, story.lang, story.idea);
      story.script = await reviewScript(env, draft);
      story.idea = ideaOf(story.script) || story.idea;
      story.status = "draft";
      await saveStory(env, story);
      await addHistory(env, titleOf(story.script), story.idea);
      await showStory(env, chatId, story);
    } catch (err) {
      console.log("Rewrite error:", err.message);
      await sendMessage(env, chatId, "❌ Error: " + err.message);
    }
    return;
  }

  if (action === "edit") {
    // Remember which story is being edited (expires after 1 hour)
    await env.STORIES.put(`pending_edit:${chatId}`, id, { expirationTtl: 3600 });
    return sendMessage(env, chatId,
      "✏️ Send your change in one message, for example:\n" +
      "• Scene 7 ki line smooth karo\n" +
      "• Ending ko aur emotional banao\n" +
      "• Ladke ka naam Aman karo");
  }
}

async function approveStory(env, chatId, story, auto) {
  if (story.status !== "draft") {
    return sendMessage(env, chatId, `ℹ️ "${titleOf(story.script)}" is already ${story.status}.`);
  }
  story.status = "approved";
  story.approvedAt = new Date().toISOString();
  await saveStory(env, story);
  await sendMessage(env, chatId, (auto ? "⏰ No reply in 5 min, so I auto-approved: " : "✅ Approved: ") +
    `${titleOf(story.script)}\n\nSending to the video studio...`);
  try {
    await triggerVideo(env, story);
  } catch (err) {
    console.log("GitHub error:", err.message);
    await sendMessage(env, chatId, "❌ Could not start video job: " + err.message);
  }
}

async function postStory(env, chatId, story, runId, auto) {
  if (["posting", "posted", "rejected"].includes(story.status)) {
    return sendMessage(env, chatId, `ℹ️ "${titleOf(story.script)}" is already ${story.status}.`);
  }
  story.status = "posting";
  await saveStory(env, story);
  await sendMessage(env, chatId, (auto ? (story.source === "evening" ? "🌙 7 PM, posting the evening reel: " : story.postAt ? "🌅 7 AM, posting the morning story: " : "⏰ No reply in 5 min, so I'm auto-posting: ") : "📤 Posting to Facebook: ") +
    `${titleOf(story.script)}\n(usually 1–3 min)`);
  try {
    await triggerGitHub(env, story.source === "evening" ? "post-evening" : "post-video", {
      id: story.id,
      run_id: runId,
      title: titleOf(story.script),
      caption: captionOf(story.script),
    });
  } catch (err) {
    console.log("GitHub error:", err.message);
    await sendMessage(env, chatId, "❌ Could not start posting: " + err.message);
  }
}

/* ---------------- Autopilot (5-minute auto-approve / auto-post) ---------------- */

async function autopilotOn(env) {
  return (await env.STORIES.get("autopilot")) !== "off"; // ON by default
}

async function getPending(env) {
  const raw = await env.STORIES.get("pending");
  return raw ? JSON.parse(raw) : [];
}

async function addPending(env, item) {
  const list = (await getPending(env)).filter(p => !(p.id === item.id && p.type === item.type));
  list.push(item);
  await env.STORIES.put("pending", JSON.stringify(list));
}

async function removePending(env, id) {
  const list = await getPending(env);
  const rest = list.filter(p => p.id !== id);
  if (rest.length !== list.length) await env.STORIES.put("pending", JSON.stringify(rest));
}

async function onVideoReady(env, id, runId, msgId) {
  if (!(await autopilotOn(env))) return;
  const story = await getStory(env, id);
  if (!story || ["posting", "posted", "rejected"].includes(story.status)) return;
  const soon = Date.now() + AUTO_WAIT_MS, atSeven = story.postAt && story.postAt - POST_LEAD_MS > soon;
  await addPending(env, { id, type: "video", run_id: String(runId), msg: msgId ? Number(msgId) : null, due: atSeven ? story.postAt - POST_LEAD_MS : soon });
  await sendMessage(env, env.OWNER_CHAT_ID,
    `⏳ "${titleOf(story.script)}" will be posted automatically ${atSeven ? "at 7:00 AM" : "in 5 minutes"}.\nTap ❌ Reject on the video to stop it.`);
}

/* ---------------- Evening mystery reel (7 PM) ---------------- */

async function startEvening(env, skip) {
  const id = "ev" + Date.now().toString(36);
  await saveStory(env, { id, source: "evening", lang: "hi", status: "draft", script: "TITLE: Evening reel\nCAPTION: #DadiKiKahani", createdAt: new Date().toISOString() });
  await triggerGitHub(env, "make-evening", { id, skip: !!skip });
  await sendMessage(env, env.OWNER_CHAT_ID, skip ? "🌙 Dropping this serial and writing a new one..." : "🌙 Making tonight's mystery reel (about 10–20 min)...");
}

// 7:00 PM India time today; if that has already passed, 5 minutes from now
function eveningDue(now) {
  const d = new Date(now);
  const at = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()) + EVENING_POST_UTC_MIN * 60 * 1000;
  return Math.max(at, now + AUTO_WAIT_MS);
}

async function onEveningReady(env, r) {
  const story = await getStory(env, r.id);
  if (!story || ["posting", "posted", "rejected"].includes(story.status)) return;
  story.script = `TITLE: ${String(r.title || "Evening reel").replace(/\s+/g, " ")}\nCAPTION: ${r.caption || "#DadiKiKahani"}`;
  await saveStory(env, story);
  if (r.hold || !(await autopilotOn(env))) return;      // a failed check, or autopilot off: waits for your tap
  await addPending(env, { id: r.id, type: "video", run_id: String(r.run_id), msg: r.msg_id ? Number(r.msg_id) : null, due: eveningDue(Date.now()) });
}

async function processPending(env) {
  const list = await getPending(env);
  if (!list.length) return;
  if (!(await autopilotOn(env))) return;

  const now = Date.now();
  const due = list.filter(p => p.due <= now);
  if (!due.length) return;
  // Remove them first so a slow run can never process the same item twice
  await env.STORIES.put("pending", JSON.stringify(list.filter(p => p.due > now)));

  const chatId = env.OWNER_CHAT_ID;
  for (const p of due) {
    try {
      const story = await getStory(env, p.id);
      if (!story) continue;
      if (p.msg) {
        await tg(env, "editMessageReplyMarkup", { chat_id: chatId, message_id: p.msg, reply_markup: { inline_keyboard: [] } });
      }
      if (p.type === "script" && story.status === "draft") await approveStory(env, chatId, story, true);
      if (p.type === "video") await postStory(env, chatId, story, p.run_id, true);
    } catch (err) {
      console.log("Autopilot error:", err.message);
      await sendMessage(env, chatId, "❌ Autopilot error: " + err.message);
    }
  }
}

function genreByLabel(label) {
  return GENRES.find(g => g.label === label) || genreOfToday();
}

/* ---------------- Story display & storage ---------------- */

async function showStory(env, chatId, story) {
  // Show a readable version: the long English picture prompts stay hidden (they are still saved and used for the video)
  const shown = story.script.split("\n").filter(l => !/^\s*\**Image prompt\**\s*:/i.test(l)).join("\n").replace(/\n{3,}/g, "\n\n");
  await sendLongMessage(env, chatId, shown);
  let ruleLine = "";
  try {
    const rc = checkScript(story.script);
    ruleLine = (rc.hard.length ? "⚠️ Rule problems: " + rc.hard.map(h => h.split(":")[0]).join(", ") : "✅ Rules passed") +
      ` · ${rc.stats.words} words · ~${rc.stats.seconds}s · ${rc.stats.shots} shots` + (rc.warn.length ? "\n📝 " + rc.warn.join("; ") : "") + "\n";
  } catch (e) { console.log("rule line failed", e.message); }
  const auto = await autopilotOn(env);
  const res = await sendMessage(env, chatId,
    ruleLine + `Story #${story.id} — what next?` + (auto ? "\n⏳ Auto-approves in 5 min if you don't tap anything." : ""), {
    reply_markup: {
      inline_keyboard: [
        [
          { text: "✅ Approve", callback_data: `approve:${story.id}` },
          { text: "🔄 Rewrite", callback_data: `rewrite:${story.id}` },
        ],
        [
          { text: "✏️ Edit", callback_data: `edit:${story.id}` },
          { text: "❌ Reject", callback_data: `reject:${story.id}` },
        ],
      ],
    },
  });
  if (auto) {
    const data = await res.json().catch(() => ({}));
    await addPending(env, { id: story.id, type: "script", msg: data.result?.message_id || null, due: Date.now() + AUTO_WAIT_MS });
  }
}

async function saveStory(env, story) {
  await env.STORIES.put(`story:${story.id}`, JSON.stringify(story));
}

async function getStory(env, id) {
  const raw = await env.STORIES.get(`story:${id}`);
  return raw ? JSON.parse(raw) : null;
}

function titleOf(script) {
  return (script.match(/TITLE:\s*(.+)/) || [])[1]?.replace(/\*\*/g, "").trim() || "Untitled";
}

function ideaOf(script) {
  return (script.match(/IDEA:\s*(.+)/) || [])[1]?.replace(/\*\*/g, "").trim() || "";
}

function captionOf(script) {
  const m = script.match(/CAPTION:\s*([\s\S]+)$/);
  return m ? m[1].replace(/\*\*/g, "").trim() : "#DadiKiKahani";
}

function sendHelp(env, chatId) {
  return sendMessage(env, chatId,
    "📖 Dadi Ki Kahani Studio\n\n" +
    "/new  → I find a fresh idea and write the story (Hindi)\n" +
    "/new en  → same, in English\n" +
    "/hi <idea>  → Hindi story from your idea\n" +
    "/en <idea>  → English story from your idea\n" +
    "/autopilot on | off  → auto-approve & auto-post after 5 min\n" +
    "/evening on | off | now | skip  → the 7 PM mystery serial\n" +
    (env.STUDIO_DB ? "/storyreview  → test stories, scores and decisions (/storyqueue, /storyhealth, /storyusage)\n/research  → save a reel you liked and learn from it\n" : "") + "\n" +
    "The morning story is made at 5 AM and posted at 7 AM 🌅");
}

/* ---------------- Gemini ---------------- */

function langLabel(lang) {
  return lang === "hi"
    ? "Hindi, written in Devanagari script (simple, everyday Hindi)"
    : "simple English";
}

function formatAndRules(lang) {
  return `Language for title, hook, narration, ending and caption: ${langLabel(lang)}.
IDEA, CHARACTERS, STYLE and Image prompts must always be in English.

Use EXACTLY this format:

IDEA: <the story premise in one short English sentence>
TITLE: <short catchy title>
HOOK: <one line of AT MOST 12 words (about 2 seconds) that opens with a question, a surprise or a moment of danger; never reveal the ending; never open with "एक बार की बात है" / "Ek baar ki baat hai" or any "once upon a time" line>

CHARACTERS:
<Name>: <fixed visual description in English: age, ethnicity, hair, skin, clothes with colours>
(list every character who appears in any image)

STYLE: ${STYLE_LINE}

SHOT 1
Narration: <ONE sentence of 6 to 12 words (it is spoken in about 2 to 4 seconds), simple natural Hindi a child can follow. Sound like a warm human storyteller: say what happens, what the character feels or says (use short spoken dialogue in many shots), and keep one shot flowing into the next.>
Image prompt: <START with the shot size: wide, medium, close-up, object or over-the-shoulder, then the camera angle> + <copy the full CHARACTERS description word-for-word for every character visible> + <exactly what is happening at this moment: the action, the facial expression, the place and background details, the lighting> + <copy the STYLE line word-for-word>. No text or words in the image.

SHOT 2
...

(EXACTLY 16 SHOTS in total. Every SHOT is one visual beat with its own picture, so the picture changes about every 4 to 5 seconds. The whole story needs: a beginning that introduces the character and place, a clear problem, the character's decision and WHY, rising trouble, a climax, a twist or emotional moment, a satisfying resolution.)

Shot variety (very important):
- Mix wide, medium, close-up, object and over-the-shoulder shots, each with a purpose (wide = place, close-up = emotion, object = clue). Never use the same shot size in two shots in a row.
- Name the light in the Image prompt: morning, golden evening, moonlight, lamp light or soft indoor light, and keep it logical for the time of day.
- A single picture cannot show walking, running or picking something up. Show the moment before or after instead (for example the empty doorway, or the object already in the hand).
- When a character's expression, action or the place changes, that is a NEW shot.
- Every Image prompt must show exactly what its Narration sentence says is happening right then (the same action, emotion and place).

ENDING: <the one-line lesson, then ONE short closing line of at most 12 words that only invites viewers to follow the Page and come back tomorrow; NEVER ask to like, share, subscribe or comment; word it differently every day>
CAPTION: <Facebook caption, 1–2 lines + 3 to 5 hashtags including #DadiKiKahani; no giveaways, no tagging people, no "like/comment/share to win or to see" style bait>

Rules:
- Family-friendly, emotional and engaging; total narration (HOOK + all Narration + ENDING) 175–195 words. Spoken Hindi runs about 2.8 words per second, so 195 words is about 70 seconds; the Reel must stay under 90 seconds, so NEVER go above 205 words (count them). Real story with feelings and detail, not a short summary.
- Cause and effect: every event happens BECAUSE of an earlier one. Explain why characters decide what they do. No sudden jumps, no unexplained events, no unrealistic endings.
- The moral must grow out of what happens; show it, do not preach it.
- Narration should flow like one continuous story told by a human storyteller. Show the reason with plain words ("क्योंकि", "इसलिए"); do not lean on filler connectors: use "तभी", "अचानक", "लेकिन" at most 3 times in the whole story. No repeated words, no filler sentences.
- At most 3 characters in the whole story. Every Image prompt copies the same description for each visible character.
- Kid-safe: nothing scary, violent or hurtful; gentle suspense only. Original idea, not a copy of any known story or character.
- Include some short, natural dialogue, a little humour or suspense where it fits, and the characters' emotional reactions.
- Keep every character's look (face, hair, clothes, proportions), the places and the art style identical in every shot.
- Put one twist or emotional moment just before the ENDING, then the one-line lesson.
- The story must be logically consistent: a character's choices and the outcome must match the moral.
- Prefer Indian settings, names and ideas; never retell a famous existing story (no Panchatantra/Akbar-Birbal/Aladdin retellings, no real people, no brands, no copyrighted characters).
- List EVERY character who appears in any image prompt in CHARACTERS and copy their description word-for-word.
- Use correct, natural, everyday Hindi grammar when writing in Hindi; write lamp as "दीया" (not "दिया").`;
}

async function writeScript(env, lang, idea) {
  const prompt = `You are the scriptwriter for "Dadi Ki Kahani", a Facebook page posting one short story every day.
Write an ORIGINAL 60–80 second story for a vertical Facebook Reel, based on this idea from the creator:
"${idea}"

${formatAndRules(lang)}`;

  return callGemini(env, prompt, 0.9);
}

async function writeAutoScript(env, lang, genre, history) {
  const used = history.slice(-60).map(h => `- ${h.t} — ${h.i}`).join("\n") || "(none yet)";
  const prompt = `You are the head writer for "Dadi Ki Kahani", a Facebook page posting one short story every day.
Invent ONE brand-new, ORIGINAL story idea and write it as a 60–80 second vertical Facebook Reel.

Today's genre: ${genre.brief}.

The idea must be clearly different from every story already made for this page (different premise, characters and twist, not just a new title):
${used}

Make the idea feel fresh: a surprising situation, a relatable everyday problem, or a twist viewers will want to share.

${formatAndRules(lang)}`;

  return callGemini(env, prompt, 1.0);
}


/* Spoken words = HOOK + every Narration + ENDING. Hindi narration runs ~2.8 words/second, and Reels must be under 90 s. */
const MAX_SPOKEN_WORDS = 232;
function spokenWords(script) {
  const clean = String(script).replace(/[*#_]+/g, "");
  const lines = [...clean.matchAll(/^\s*(?:HOOK|Narration|ENDING)\s*:\s*(.+)$/gim)].map(m => m[1]);
  return lines.join(" ").split(/\s+/).filter(Boolean).length;
}

async function lengthGuard(env, script) {
  for (let i = 0; i < 3; i++) {
    const words = spokenWords(script);
    if (words <= MAX_SPOKEN_WORDS) return script;
    console.log(`Script has ${words} spoken words (max ${MAX_SPOKEN_WORDS}); shortening, round ${i + 1}`);
    const prompt = `This Reel script has ${words} spoken words (HOOK + every Narration line + ENDING). It must have at most 225, because spoken Hindi runs about 2.8 words per second and the video must stay under 90 seconds.
Shorten it to 195–225 words:
- merge or remove the least important SHOTs (keep 14 to 20 SHOTs), tighten the sentences;
- the ENDING stays a one-line lesson plus ONE short closing line of at most 15 words;
- keep the story logic and cause and effect, the HOOK, CHARACTERS and STYLE, the format, and make every remaining Image prompt still match its Narration (copy the CHARACTERS descriptions word-for-word).
Return ONLY the full shortened script in exactly the same format, nothing else.

Script:
${script}`;
    script = await callGemini(env, prompt, 0.3);
  }
  return script;
}


// ==RULES-START==
const STYLE_LINE = "warm 2D Indian storybook illustration, soft lighting, vertical 9:16";
const PALETTE_LINE = "colour palette: warm yellow, sky blue, soft green, brick red, cream";
const NO_TEXT_LINE = "No text, letters, logos or watermarks in the picture.";
const BANNED_TERMS = /(doraemon|chhota bheem|chota bheem|motu patlu|mickey|disney|pixar|marvel|pokemon|peppa|tom and jerry|spider-?man|batman|superman|hello kitty|minion|coca[- ]?cola|pepsi|mcdonald)/i;

function parseScript(script) {
  const clean = String(script).replace(/[*#_]+/g, "");
  const one = (k) => { const m = clean.match(new RegExp("^[ \\t]*" + k + "[ \\t]*:[ \\t]*(.+)$", "im")); return m ? m[1].trim() : ""; };
  const all = (k) => [...clean.matchAll(new RegExp("^[ \\t]*" + k + "[ \\t]*:[ \\t]*(.*)$", "gim"))].map(m => m[1].trim());
  return { clean, hook: one("HOOK"), ending: one("ENDING"), narr: all("Narration"), imgs: all("Image prompt") };
}
const wc = (t) => String(t || "").split(/\s+/).filter(Boolean).length;

function shotSize(img) {
  const t = String(img).toLowerCase().slice(0, 90);
  if (/over[- ]the[- ]shoulder/.test(t)) return "ots";
  if (/close[- ]?up|extreme close/.test(t)) return "close";
  if (/\bobject\b|detail shot|insert shot/.test(t)) return "object";
  if (/\bwide\b|establishing|long shot/.test(t)) return "wide";
  if (/\bmedium\b|mid shot|waist/.test(t)) return "medium";
  return "?";
}

function checkScript(script) {
  const P = parseScript(script);
  const hard = [], warn = [];
  const words = spokenWords(script);
  const shots = P.narr.length;
  if (words > 205) hard.push(`LEN-001: the story has ${words} spoken words; it must be at most 205 (aim for 175 to 195). Cut the least important lines.`);
  else if (words < 160) warn.push(`story is short (${words} words)`);
  if (shots < 14 || shots > 18) hard.push(`STORY-006: ${shots} SHOTs; it must be exactly 16.`);
  if (P.imgs.length !== shots) hard.push(`STORY-007: ${shots} Narration lines but ${P.imgs.length} Image prompts; every SHOT needs both.`);
  if (wc(P.hook) > 14) hard.push(`STORY-002: the HOOK has ${wc(P.hook)} words; it must be at most 12.`);
  if (/एक बार की बात है|once upon|ek baar ki baat/i.test(P.hook)) hard.push("STORY-002: the HOOK must not start with 'once upon a time' / 'एक बार की बात है'.");
  const last = String(P.ending).split(/[।.!?]/).map(x => x.trim()).filter(Boolean).pop() || "";
  if (wc(last) > 15) hard.push(`STORY-003: the closing line of the ENDING has ${wc(last)} words; it must be at most 12.`);
  if (/लाइक|शेयर|सब्सक्राइब|कमेंट|कमेन्ट|\blike\b|\bshare\b|subscribe|comment/i.test(last)) hard.push("STORY-003: the closing line must not ask viewers to like, share, subscribe or comment; it may only invite them to follow and come back tomorrow.");
  for (let i = 1; i < P.imgs.length; i++) {
    const a = shotSize(P.imgs[i - 1]), b = shotSize(P.imgs[i]);
    if (a !== "?" && a === b) { hard.push(`CAM-001: SHOT ${i} and SHOT ${i + 1} use the same shot size (${a}); change one of them.`); break; }
  }
  const fillers = (P.narr.join(" ").match(/तभी|अचानक|लेकिन/g) || []).length;
  if (fillers > 3) hard.push(`STORY-005: the filler connectors "तभी/अचानक/लेकिन" appear ${fillers} times; use at most 3 in the story. Show cause with "क्योंकि"/"इसलिए" or plain sentences.`);
  if (BANNED_TERMS.test(P.clean)) hard.push("ORIG-001: the script names a famous character or brand; remove it.");
  if (P.imgs.length && !/(light|glow|sunset|dusk|moon|lamp|lantern|sunlight|shadow|dawn|golden)/i.test(P.imgs.join(" "))) warn.push("no lighting mood named in the picture prompts");
  const long = P.narr.filter(n => wc(n) > 14).length;
  if (long) warn.push(`${long} narration line(s) over 14 words`);
  return { hard, warn, stats: { words, shots, seconds: Math.round(words / 2.8) } };
}

async function ruleGuard(env, script) {
  let best = script, bestN = checkScript(script).hard.length;
  for (let i = 0; i < 2 && bestN > 0; i++) {
    const r = checkScript(best);
    console.log(`Rule check: ${r.hard.length} hard failure(s), round ${i + 1}: ${r.hard.join(" | ")}`);
    const prompt = `This Reel script for "Dadi Ki Kahani" breaks these rules:
${r.hard.map(h => "- " + h).join("\n")}

Fix ONLY these problems and change nothing else. Keep the story, the cause and effect, CHARACTERS and the format. Every SHOT must keep its Narration and its Image prompt that matches it.
Return ONLY the full corrected script in exactly the same format (IDEA, TITLE, HOOK, CHARACTERS, STYLE, SHOTs, ENDING, CAPTION), nothing else.

Script:
${best}`;
    let next;
    try { next = await callGemini(env, prompt, 0.3); } catch (e) { console.log("ruleGuard Gemini error:", e.message); break; }
    const n = checkScript(next).hard.length;
    if (n <= bestN) { best = next; bestN = n; }
  }
  return best;
}

function houseStyle(script) {
  const P = parseScript(script);
  const oldStyle = P.clean.match(/^[ \t]*STYLE[ \t]*:[ \t]*(.+)$/im);
  const oldVal = oldStyle ? oldStyle[1].trim() : "";
  return String(script).split("\n").map(line => {
    const sm = line.match(/^(\s*\**\s*STYLE\s*\**\s*:\s*\**\s*)(.*)$/i);
    if (sm && !/^\s*\**\s*Image prompt/i.test(line)) return sm[1] + STYLE_LINE;
    const im = line.match(/^(\s*\**\s*Image prompt\s*\**\s*:\s*\**\s*)(.*)$/i);
    if (!im) return line;
    let body = im[2].replace(/\bNo text[^.]*\.?/gi, "").replace(/colour palette:[^.]*\.?/gi, "").trim();
    if (oldVal && body.includes(oldVal)) body = body.replace(oldVal, STYLE_LINE);
    else if (!body.includes(STYLE_LINE)) body = body.replace(/[.\s]+$/, "") + ". " + STYLE_LINE;
    body = body.replace(/[.\s]+$/, "") + ". " + PALETTE_LINE + ". " + NO_TEXT_LINE;
    return im[1] + body;
  }).join("\n");
}

async function finalizeScript(env, script) {
  return houseStyle(await ruleGuard(env, script));
}
// ==RULES-END==

async function reviewScript(env, script) {
  return finalizeScript(env, await reviewOnce(env, script));
}

async function reviewOnce(env, script) {
  const prompt = `You are a strict story editor for "Dadi Ki Kahani", a Facebook page of short story Reels.
Check this Reel script and FIX every problem you find. Do not make it shorter or more summary-like.
1. HOOK: opens in the first 2 seconds with a question, surprise or danger (never "Ek baar ki baat hai") and does not reveal the ending. The ENDING has a one-line lesson plus ONE short follow-and-come-back-tomorrow line of at most 12 words; it never asks viewers to like, share, subscribe or comment.
2. STORY FLOW: clear beginning, character introduction, problem, development, climax, resolution and satisfying ending. Every event has a cause; characters' decisions are explained and lead to the next event; no sudden jumps, unexplained events or unrealistic endings; the moral grows out of the story.
3. NARRATION: sounds like a professional human storyteller, not disconnected AI sentences; simple, natural, expressive Hindi; sentences connect smoothly; has meaningful dialogue, emotion, suspense or humour; no repetition, filler or hard vocabulary; a child understands what is happening, why, and what comes next.
4. SHOTS: EXACTLY 16 SHOTs, each with ONE sentence of 6 to 12 words; each Image prompt starts with its shot size. Each Image prompt shows exactly what its Narration sentence says at that moment (action, expression, place). Shot types are varied (wide, medium, close-up, reaction, environment); the same shot size is never used twice in a row; the light is named; no repeated pictures; no shot depends on walking, running or picking up (show the moment before or after).
5. LENGTH: total narration (HOOK + all Narration + ENDING) between 175 and 195 words (spoken Hindi is about 2.8 words per second; never above 205). The HOOK is at most 12 words. Filler connectors "तभी", "अचानक", "लेकिन" appear at most 3 times in the whole story. At most 3 characters.
6. CONSISTENCY: every character in any Image prompt is listed in CHARACTERS; each Image prompt copies the CHARACTERS description and the STYLE line word-for-word; places and clothes stay the same; no text in images.
7. ORIGINALITY AND SAFETY: not a retelling of a famous story; no real people, brands or copyrighted characters; family-friendly, nothing violent or scary for kids, hateful or misleading.

Return ONLY the improved full script in exactly the same format (IDEA, TITLE, HOOK, CHARACTERS, STYLE, SHOTs, ENDING, CAPTION).
No notes, no explanations, no markdown.

Script:
${script}`;

  return callGemini(env, prompt, 0.4);
}

async function editScript(env, script, instruction) {
  return finalizeScript(env, await editOnce(env, script, instruction));
}

async function editOnce(env, script, instruction) {
  const prompt = `You are the scriptwriter for "Dadi Ki Kahani". Below is the current Reel script.
Apply the creator's requested change and return the FULL updated script in exactly the same format
(IDEA, TITLE, HOOK, CHARACTERS, STYLE, SHOTs, ENDING, CAPTION).
Change only what the request needs; keep everything else the same.
If a character's look changes, update CHARACTERS and every Image prompt to match, word-for-word.
Return only the script, nothing else.

Creator's change request: "${instruction}"

Current script:
${script}`;

  return callGemini(env, prompt, 0.5);
}

async function callGemini(env, prompt, temperature) { for (let a = 0; a < 3; a++) { try { return await callGeminiOnce(env, prompt, temperature); } catch (e) { if (a === 2 || !/^(429|500|503)\b/.test(e.message)) throw e; console.log("Gemini busy, retrying:", e.message); await new Promise(r => setTimeout(r, 2000 * (a + 1))); } } }
async function callGeminiOnce(env, prompt, temperature) {
  const res = await fetch(
    `https://generativelanguage.googleapis.com/v1beta/models/${MODEL}:generateContent`,
    {
      method: "POST",
      headers: { "content-type": "application/json", "x-goog-api-key": env.GEMINI_API_KEY },
      body: JSON.stringify({
        contents: [{ parts: [{ text: prompt }] }],
        generationConfig: { temperature, maxOutputTokens: 16384 },
      }),
    }
  );
  const data = await res.json();
  if (!res.ok) throw new Error(`${res.status} ${data.error?.message || "Gemini request failed"}`);

  const text = data.candidates?.[0]?.content?.parts?.map(p => p.text || "").join("");
  if (!text) throw new Error("Gemini returned an empty answer");
  return text.replace(/^```\w*\s*|```\s*$/g, "").trim();
}

/* ---------------- Telegram helpers ---------------- */

async function tg(env, method, body) {
  const res = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) console.log(`Telegram ${method} error:`, res.status, await res.text());
  return res;
}

function sendMessage(env, chatId, text, extra = {}) {
  return tg(env, "sendMessage", { chat_id: chatId, text, ...extra });
}

async function sendLongMessage(env, chatId, text) {
  for (let i = 0; i < text.length; i += 4000) {
    await sendMessage(env, chatId, text.slice(i, i + 4000));
  }
}

/* ---------------- Evening Story Studio (experiment) ----------------
   Reads the private D1 store and writes the owner's wishes into it; the studio job on GitHub carries them out.
   Off until the binding STUDIO_DB exists. It cannot render or post anything. */

const ST_PAGE = 3500;
const ST_ID = /^[a-z]{3}-\d{6}-[0-9a-f]{6}$/;
const ST_CONFIRM = {
  reject: "Send this story back to the writer? Its episodes leave the reserve until the new version is approved.",
  regenerate: "Drop this story completely and write a different idea? This cannot be undone.",
};
const stAll = async (env, sql, ...a) => (await env.STUDIO_DB.prepare(sql).bind(...a).all()).results || [];
const stRun = async (env, sql, ...a) => (await env.STUDIO_DB.prepare(sql).bind(...a).run()).meta?.changes || 0;
const stAgo = (at) => { const m = Math.max(0, Math.round((Date.now() / 1000 - at) / 60)); return m < 120 ? `${m} min ago` : `${Math.round(m / 60)} h ago`; };

async function stStory(env, id) {
  const rows = id
    ? await stAll(env, "SELECT id,status,stage,version,data FROM stories WHERE id=?", id)
    : await stAll(env, "SELECT id,status,stage,version,data FROM stories WHERE status<>'cleaned' ORDER BY CASE WHEN status IN ('held','rejected') THEN 0 ELSE 1 END, updated DESC LIMIT 1");
  return rows[0] ? { ...rows[0], version: Number(rows[0].version), data: JSON.parse(rows[0].data) } : null;
}

function stButtons(s) {
  const b = (text, action) => ({ text, callback_data: `st:${action}:${s.id}:${s.version}` });
  const read = [b("📖 First draft", "draft"), b("📗 Newest", "final"), b("🔀 Changes", "compare"), b("📄 Full report", "file")];
  const act = [];
  if (["held", "rejected"].includes(s.status)) act.push(b("✅ Approve", "approve"));
  if (["held", "paused"].includes(s.status)) act.push(b("🔁 Retry", "retry"));
  if (["held", "rejected", "ready", "paused"].includes(s.status)) act.push(b("↩️ Send back", "reject"), b("🗑️ New idea", "regenerate"));
  return { reply_markup: { inline_keyboard: [read.slice(0, 2), read.slice(2), act.slice(0, 2), act.slice(2)].filter(r => r.length) } };
}

async function stText(env, s, kind) {
  const d = s.data, drafts = d.drafts || [];
  if (!drafts.length) return "No text has been written yet.";
  if (kind === "draft") return `First draft by ${drafts[0].writer.provider}\n\n${drafts[0].story}`;
  if (kind === "final") return `Version ${drafts.length} by ${drafts.at(-1).writer.provider} (status: ${s.status})\n\n${drafts.at(-1).story}` + (d.parts || []).map(p => `\n\n— Episode ${p.part}: ${p.title}\nReveal: ${p.reveal}\n${p.cliffhanger ? "Cliffhanger: " + p.cliffhanger : "Finale"}`).join("");
  const [r] = await stAll(env, "SELECT markdown FROM reports WHERE story_id=?", s.id);
  return r?.markdown.split("## What changed between the versions\n")[1]?.split("\n## ")[0].trim() || "Nothing to compare yet.";
}

async function stPage(env, chatId, s, kind, n) {
  const text = await stText(env, s, kind), chars = [...text], pages = Math.max(1, Math.ceil(chars.length / ST_PAGE));
  n = Math.min(Math.max(0, n), pages - 1);
  const go = (label, k) => ({ text: label, callback_data: `st:${kind}:${s.id}:${s.version}:${k}` });
  const row = [n > 0 && go("⬅️ Back", n - 1), n < pages - 1 && go("Next ➡️", n + 1)].filter(Boolean);
  return sendMessage(env, chatId, chars.slice(n * ST_PAGE, (n + 1) * ST_PAGE).join("") + (pages > 1 ? `\n\n(${n + 1}/${pages})` : ""), { protect_content: true, ...(row.length ? { reply_markup: { inline_keyboard: [row] } } : {}) });
}

async function stFile(env, chatId, s) {
  const [r] = await stAll(env, "SELECT markdown FROM reports WHERE story_id=?", s.id);
  if (!r) return sendMessage(env, chatId, "There is no report yet.");
  const form = new FormData();
  form.append("chat_id", String(chatId));
  form.append("caption", "Private story report. Not published.");
  form.append("document", new Blob([r.markdown], { type: "text/markdown" }), `story_${s.id}.md`);
  const res = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendDocument`, { method: "POST", body: form });
  if (!res.ok) return sendMessage(env, chatId, "❌ Telegram did not accept the report file.");
}

// a critical problem can never be waved through; the studio job checks this again on its own
const stBlocked = (s) => (s.data.issues || []).filter(i => i.state === "open" && (i.severity === "critical" || ["safety", "plot_hole", "misleading_hook", "unsupported_ending"].includes(i.kind))).map(i => i.problem).concat(s.data.hold === "safety" ? [s.data.reason] : []);

async function stAsk(env, chatId, s, action, note = "") {
  const allowed = { approve: ["held", "rejected"], retry: ["held", "paused"], reject: ["held", "rejected", "ready", "paused"], regenerate: ["held", "rejected", "ready", "paused"] }[action];
  if (!allowed.includes(s.status)) return sendMessage(env, chatId, `Not possible now: the story is "${s.status}".`);
  const stop = action === "approve" ? stBlocked(s) : [];
  if (stop.length) return sendMessage(env, chatId, "⛔ Your approval cannot skip these checks:\n• " + stop.slice(0, 4).map(t => String(t).slice(0, 200)).join("\n• "));
  const n = await stRun(env, "INSERT OR IGNORE INTO requests (id,story_id,action,note,at) VALUES (?,?,?,?,?)", `${s.id}:${action}:${s.version}`, s.id, action, String(note).slice(0, 500), Math.floor(Date.now() / 1000));
  return sendMessage(env, chatId, n ? `✅ Noted: ${action} (${s.id}). The next studio run carries it out and answers here.` : "Already noted. It is done only once.");
}

const stConfirm = (env, chatId, s, action) => sendMessage(env, chatId, `⚠️ “${s.data.title || s.id}”\n${ST_CONFIRM[action]}`, { reply_markup: { inline_keyboard: [[
  { text: "Yes, do it", callback_data: `st:${action}!:${s.id}:${s.version}` }, { text: "No", callback_data: `st:no:${s.id}:${s.version}` }]] } });

async function studioText(env, chatId, text) {
  if (!env.STUDIO_DB) return sendMessage(env, chatId, "🧪 The story studio is not connected to this bot yet.");
  const [, name, rest] = text.match(/^\/story([a-z]+)\s*([\s\S]*)$/i), cmd = name.toLowerCase();
  try {
    if (cmd === "queue") return await stQueue(env, chatId);
    if (cmd === "usage") return await stUsage(env, chatId);
    if (cmd === "health") return await stHealth(env, chatId);
    const kinds = { draft: "draft", final: "final", compare: "compare" };
    if (cmd !== "review" && !kinds[cmd] && !["approve", "retry", "reject", "regenerate"].includes(cmd)) {
      return await sendMessage(env, chatId, "🧪 Story studio\n/storyreview [ID]\n/storydraft · /storyfinal · /storycompare [ID]\n/storyqueue · /storyhealth · /storyusage\n/storyapprove · /storyretry [ID]\n/storyreject [ID] <your wish>\n/storyregenerate [ID]");
    }
    const first = rest.trim().split(/\s+/)[0] || "", hasId = ST_ID.test(first), note = hasId ? rest.trim().slice(first.length).trim() : rest.trim();
    if (first && !hasId && cmd !== "reject") return await sendMessage(env, chatId, "That is not a story ID. Example: /story" + cmd + " hor-261229-1a2b3c");
    const s = await stStory(env, hasId ? first : "");
    if (!s) return await sendMessage(env, chatId, hasId ? "❌ I do not know this story ID." : "There are no stories yet.");
    if (kinds[cmd]) return await stPage(env, chatId, s, cmd, 0);
    if (cmd === "review") {
      const [r] = await stAll(env, "SELECT summary FROM reports WHERE story_id=?", s.id);
      return await sendMessage(env, chatId, r?.summary || `Story ${s.id}: ${s.status}`, { protect_content: true, ...stButtons(s) });
    }
    if (ST_CONFIRM[cmd]) {
      if (note) await env.STORIES.put(`studio_note:${s.id}`, note.slice(0, 500), { expirationTtl: 3600 });
      return await stConfirm(env, chatId, s, cmd);
    }
    return await stAsk(env, chatId, s, cmd);
  } catch (err) {
    console.log("Studio command error:", err.name);
    return sendMessage(env, chatId, "❌ The story store did not answer. Please try again.");
  }
}

async function studioButton(env, cq) {
  const chatId = cq.message?.chat?.id;
  const [, action, id, version, page] = String(cq.data).split(":");
  await tg(env, "answerCallbackQuery", { callback_query_id: cq.id });
  if (!env.STUDIO_DB || String(chatId) !== String(env.OWNER_CHAT_ID) || !ST_ID.test(id || "") || !/^\d{1,9}$/.test(version || "")) return;
  try {
    const clear = () => tg(env, "editMessageReplyMarkup", { chat_id: chatId, message_id: cq.message.message_id, reply_markup: { inline_keyboard: [] } });
    if (action === "no") { await clear(); return await sendMessage(env, chatId, "Nothing was changed."); }
    if (action === "posted" || action === "notposted") {
      await clear();
      // Bind the decision to the attempt shown in this keyboard, never the latest token.
      const attempt = page;
      const expired = () => sendMessage(env, chatId, "This button is old. Please check /storyqueue again.");
      if (!/^[0-9a-f]{24}$/.test(attempt || "")) return await expired();
      const key = `${id}:out:${version}:${attempt}`;
      const n = await stRun(env, "INSERT OR IGNORE INTO requests (id,story_id,action,note,at) SELECT ?,story_id,?,part,? FROM episodes WHERE story_id=? AND part=? AND status='unclear' AND attempt_id=?",
        key, action, Math.floor(Date.now() / 1000), id, Number(version), attempt);
      if (!n && !(await stAll(env, "SELECT 1 FROM requests WHERE id=?", key)).length) return await expired();
      return await sendMessage(env, chatId, n ? "✅ Noted." : "Already noted.");
    }
    const s = await stStory(env, id);
    if (!s) return await sendMessage(env, chatId, "❌ I do not know this story ID.");
    if (["draft", "final", "compare"].includes(action)) return await stPage(env, chatId, s, action, Number(page) || 0);
    if (action === "file") return await stFile(env, chatId, s);
    const real = action.replace(/!$/, "");
    if (!["approve", "retry", "reject", "regenerate"].includes(real)) return;
    await clear();
    if (s.version !== Number(version)) return await sendMessage(env, chatId, `This button is old; the story has changed. Send /storyreview ${id}`);
    if (ST_CONFIRM[real] && !action.endsWith("!")) return await stConfirm(env, chatId, s, real);
    const note = real === "reject" ? (await env.STORIES.get(`studio_note:${id}`)) || "" : "";
    return await stAsk(env, chatId, s, real, note);
  } catch (err) {
    console.log("Studio button error:", err.name);
    return sendMessage(env, chatId, "❌ The story store did not answer. Please try again.");
  }
}

async function stQueue(env, chatId) {
  const rows = await stAll(env, "SELECT e.story_id,e.part,e.status,e.title,e.attempt_id,s.title AS series,s.genre FROM episodes e JOIN stories s ON s.id=e.story_id WHERE s.status='ready' AND e.status<>'published' ORDER BY s.seq,e.part");
  const icon = { ready: "✅", publishing: "📤", unclear: "❓" }, lostAt = rows.findIndex(r => r.status === "unclear"), ready = rows.filter(r => r.status === "ready").length, stock = rows.filter((r, i) => r.status === "ready" && (lostAt < 0 || i < lostAt)).length;
  let text = `🌙 Reserve (test): ${stock} of 7 evenings can be shown now\n` + (ready > stock ? `⛔ ${ready - stock} more wait behind an unconfirmed episode\n` : ""), last = "";
  for (const r of rows.slice(0, 40)) {
    if (r.story_id !== last) text += `\n${r.genre}: ${r.series} (${r.story_id})\n`;
    last = r.story_id;
    text += `${icon[r.status] || "•"} ${r.part}. ${r.title}\n`;
  }
  const lost = rows.filter(r => r.status === "unclear").slice(0, 5);
  if (lost.length) text += "\n❓ = nobody knows if it was posted. Look at the Page first, then answer:";
  const extra = lost.length ? { reply_markup: { inline_keyboard: lost.map(r => [{ text: `Part ${r.part} is posted`, callback_data: `st:posted:${r.story_id}:${r.part}:${r.attempt_id}` }, { text: "It is not posted", callback_data: `st:notposted:${r.story_id}:${r.part}:${r.attempt_id}` }]) } } : {};
  return sendMessage(env, chatId, (rows.length ? text : text + "\nEmpty.") + "\nThe live 7 PM serial has its own queue and is not changed by this.", extra);
}

async function stHealth(env, chatId) {
  const [h] = await stAll(env, "SELECT value,at FROM meta WHERE key='health'");
  const counts = await stAll(env, "SELECT status,COUNT(*) AS n FROM stories GROUP BY status");
  const wait = await stAll(env, "SELECT COUNT(*) AS n FROM requests WHERE done=0");
  return sendMessage(env, chatId, ("🩺 Story studio\n" + (h ? `Last run ${stAgo(h.at)}:\n${h.value}` : "It has not run yet.") + `\n\nStories now: ${counts.map(c => `${c.n} ${c.status}`).join(", ") || "none"}\nYour open wishes: ${wait[0]?.n || 0}`).slice(0, 4000));
}

async function stUsage(env, chatId) {
  const day = new Date(Date.now()).toISOString().slice(0, 10), google = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Los_Angeles", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(Date.now()));
  const rows = await stAll(env, "SELECT * FROM usage WHERE (provider<>'gemini' AND day=?) OR (provider='gemini' AND day=?) ORDER BY provider", day, google);       // every provider counts by its own day
  const [c] = await stAll(env, "SELECT value FROM meta WHERE key='claude_usage'");
  let claude = "not available";
  try {
    const u = JSON.parse(c.value), old = Date.now() / 1000 - u.at > 900;
    if (u.weekly !== undefined) claude = `week ${u.weekly}% (limit 80%), five hours ${u.session}% (limit 70%), read ${stAgo(u.at)}${old ? ". Too old, so Claude is skipped" : ""}`;
  } catch { /* no reading yet */ }
  return sendMessage(env, chatId, "📊 What the studio itself used today\n" + (rows.map(r => `${r.provider}: ${r.calls} calls, ${Number(r.tokens_in) + Number(r.tokens_out)} tokens${r.provider === "cloudflare" ? `, about ${Math.round(r.neurons)} neurons` : ""}`).join("\n") || "nothing yet")
    + `\n\nClaude plan: ${claude}\nHow much free allowance Gemini, Groq and Cloudflare have left in total: not available (they do not tell us).`);
}

/* ---------------- Story research (experiment) ----------------
   Same private D1 binding STUDIO_DB. The bot only stores links, ratings and wishes and shows what is there; it opens no link and asks no AI. */

const RS_ID = /^R[0-9a-f]{12}$/;
const RS_FOCUS = ["Storytelling", "Opening hook", "Suspense", "Narration", "Animation", "Camera", "Lighting", "Ending", "Everything"];
const RS_SCORES = ["interest", "hook", "story", "narration", "animation", "ending"], RS_YESNO = ["next_episode", "watch_again", "would_share"], RS_WORDS = ["favourite", "boring", "stopped_because", "stayed_because", "technique", "notes"];
const rsNow = () => Math.floor(Date.now() / 1000);
const rsHash = async (text, n = 12) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)))].map(b => b.toString(16).padStart(2, "0")).join("").slice(0, n);

// the same rules as research_engine/urls.py; both are tested with research_engine/tests/links.json
function rsLink(link) {
  const hosts = { "youtube.com": "youtube", "m.youtube.com": "youtube", "youtu.be": "youtube", "instagram.com": "instagram", "facebook.com": "facebook", "m.facebook.com": "facebook", "web.facebook.com": "facebook", "fb.watch": "facebook" };
  link = String(link || "").trim();
  if (link.length > 500 || !/^[\x21-\x7e]+$/.test(link) || /[<>"'\\]/.test(link)) return null;
  let u; try { u = new URL(/^[a-z][a-z0-9+.-]*:/i.test(link) ? link : "https://" + link); } catch { return null; }
  const host = u.hostname.replace(/^www\./, ""), path = u.pathname.replace(/\/+$/, ""), v = u.searchParams.get("v") || "";
  if (!["https:", "http:"].includes(u.protocol) || u.username || u.password || !["", "80", "443"].includes(u.port) || !Object.hasOwn(hosts, host)) return null;
  let m;
  if (hosts[host] === "youtube") {
    m = host === "youtu.be" ? path.match(/^\/([\w-]{11})$/) : path.match(/^\/(?:shorts|live|embed)\/([\w-]{11})$/);
    const code = m ? m[1] : path === "/watch" ? v : "";
    return /^[\w-]{11}$/.test(code) ? ["youtube", "https://www.youtube.com/watch?v=" + code] : null;
  }
  if (hosts[host] === "instagram") return (m = path.match(/^(?:\/[\w.]{1,30})?\/(?:reel|reels|p|tv)\/([\w-]{5,40})$/)) && m[1] !== "audio" ? ["instagram", `https://www.instagram.com/reel/${m[1]}/`] : null;
  if (host === "fb.watch") return /^\/[\w-]{5,40}$/.test(path) ? ["facebook", `https://fb.watch${path}/`] : null;
  m = path.match(/^\/reel\/(\d{5,25})$/) || path.match(/^\/[\w.-]+\/videos\/(?:[\w.-]+\/)?(\d{5,25})$/);
  const code = m ? m[1] : ["/watch", "/video.php"].includes(path) ? v : "";
  if (/^\d{5,25}$/.test(code)) return ["facebook", `https://www.facebook.com/reel/${code}`];
  return (m = path.match(/^\/share\/([rv])\/([\w-]{5,40})$/)) ? ["facebook", `https://www.facebook.com/share/${m[1]}/${m[2]}/`] : null;
}

const rsJob = async (env, kind, ref, payload) => stRun(env, "INSERT OR IGNORE INTO research_jobs (id,kind,ref_id,payload,at) VALUES (?,?,?,?,?)", "J" + await rsHash(`${kind}|${ref}|${payload}`), kind, ref, payload, rsNow());
const rsRate = async (env, id, name, score, text = "") => stRun(env, "INSERT INTO research_feedback (ref_id,name,score,text,at) VALUES (?,?,?,?,?) ON CONFLICT(ref_id,name) DO UPDATE SET score=excluded.score,text=excluded.text,at=excluded.at", id, name, score, text.slice(0, 600), rsNow());

async function rsPages(env, chatId, name, rows, page, head) {
  const size = 8, pages = Math.max(1, Math.ceil(rows.length / size)), n = Math.min(Math.max(0, page), pages - 1);
  const go = (text, k) => ({ text, callback_data: `rs:${name}:x:${k}` }), nav = [n > 0 && go("⬅️ Back", n - 1), n < pages - 1 && go("Next ➡️", n + 1)].filter(Boolean);
  return sendMessage(env, chatId, `${head}\n\n${rows.slice(n * size, (n + 1) * size).join("\n") || "Nothing yet."}${pages > 1 ? `\n\n(${n + 1}/${pages})` : ""}`.slice(0, 4000), { disable_web_page_preview: true, ...(nav.length ? { reply_markup: { inline_keyboard: [nav] } } : {}) });
}

async function rsShow(env, chatId, name, page = 0, words = "") {
  if (name === "library" || name === "hook" || name === "search") {
    const w = words.toLowerCase().split(/[^\p{L}\p{M}\p{N}-]+/u).filter(x => x.length > 2).slice(0, 6);
    const where = [name === "hook" ? "kind='hook'" : "1=1", "status<>'retired'"].concat(w.length ? ["(" + w.map(() => "instr(search,?)>0 OR instr(lower(name),?)>0").join(" OR ") + ")"] : []).join(" AND ");
    const rows = await stAll(env, `SELECT id,name,status,data,search FROM research_techniques WHERE ${where} ORDER BY id LIMIT 200`, ...w.flatMap(x => [x, x]));
    const hits = r => w.filter(x => (r.search + " " + r.name.toLowerCase()).includes(x)).length;
    rows.sort((a, b) => hits(b) - hits(a));
    const list = rows.map(r => { const d = JSON.parse(r.data); return `• ${r.name} [${r.status}]: ${d.structure.join(" → ")}${name === "library" ? "" : `\n   Example: ${d.example_hi}`}`; });
    return rsPages(env, chatId, name === "library" ? "library" : name, w.length ? list.slice(0, 8) : list, page, name === "hook" ? "🎣 Openings" : name === "search" ? `🔎 ${words.slice(0, 80)}` : "📚 Techniques");
  }
  if (name === "pending") {
    const rows = await stAll(env, "SELECT id,status,url,ref_key,access FROM research_refs WHERE status IN ('submitted','blocked','analysed') ORDER BY updated DESC LIMIT 100");
    const ready = rows.filter(r => r.status === "analysed").slice(0, 5);
    await rsPages(env, chatId, "pending", rows.map(r => `• ${r.id} ${r.status === "analysed" ? "analysed, waits for your OK" : "waits for analysis"}\n   ${r.url || r.ref_key}`), page, "⏳ Waiting references");
    if (ready.length && !page) await sendMessage(env, chatId, "Approve the finished analyses?", { reply_markup: { inline_keyboard: ready.map(r => [{ text: `✅ ${r.id}`, callback_data: `rs:approve:${r.id}:0` }, { text: "❌ Reject", callback_data: `rs:reject:${r.id}:0` }]) } });
    return;
  }
  if (name === "trend") {
    const since = rsNow() - 30 * 86400;
    const rows = await stAll(env, "SELECT t.name,COUNT(*) AS n FROM research_ref_techniques x JOIN research_refs r ON r.id=x.ref_id JOIN research_techniques t ON t.id=x.technique_id WHERE r.status IN ('approved','analysed') AND r.updated>=? GROUP BY t.id ORDER BY n DESC LIMIT 10", since);
    const [c] = await stAll(env, "SELECT COUNT(*) AS n FROM research_refs WHERE status IN ('approved','analysed') AND updated>=?", since);
    return sendMessage(env, chatId, `📈 Seen in our research, last 30 days (${c.n} references)\n\n${rows.map(r => `• ${r.name}: ${r.n}`).join("\n") || "Nothing yet."}\n\nThis is only what we looked at, not what is popular everywhere.`);
  }
  if (name === "stats") {
    const one = async sql => (await stAll(env, sql))[0].n;
    return sendMessage(env, chatId, `📊 Research\n\nReferences: ${await one("SELECT COUNT(*) AS n FROM research_refs")} (${await one("SELECT COUNT(*) AS n FROM research_refs WHERE status='approved'")} approved)\nTechniques: ${await one("SELECT COUNT(*) AS n FROM research_techniques")}\nYour ratings: ${await one("SELECT COUNT(*) AS n FROM research_feedback")}\nOwn channel numbers: ${await one("SELECT COUNT(*) AS n FROM research_results")}\nOpen wishes: ${await one("SELECT COUNT(*) AS n FROM research_jobs WHERE state IN ('queued','working')")}`);
  }
  if (name === "suggest") {
    const rows = await stAll(env, "SELECT title,genre,status,score,data FROM research_concepts WHERE status IN ('proposed','chosen','check') ORDER BY at DESC LIMIT 40");
    return rsPages(env, chatId, "suggest", rows.map(r => { const d = JSON.parse(r.data); return `• ${r.title} (${r.genre}, ${r.status === "chosen" ? "used" : r.status === "check" ? "check originality first" : "free"}${r.score ? `, ${r.score}/100` : ""})\n   ${d.premise}`; }), page, "💡 Story ideas from research-informed runs");
  }
  const kind = name === "weekly" ? "weekly" : "daily";
  const [r] = await stAll(env, "SELECT period,markdown FROM research_reports WHERE kind=? ORDER BY period DESC LIMIT 1", kind);
  if (kind === "daily" && !r) return rsShow(env, chatId, "stats");
  return r ? sendLongMessage(env, chatId, r.markdown) : sendMessage(env, chatId, "There is no weekly report yet. It is written by the next research run.");
}

const rsAskFocus = (env, chatId, id, isNew) => sendMessage(env, chatId, `${isNew ? "🔎 Saved" : "🔎 I already know this one"} (${id}).\nWhat interests you in it?`, { reply_markup: { inline_keyboard: [0, 3, 6].map(i => RS_FOCUS.slice(i, i + 3).map((text, k) => ({ text, callback_data: `rs:focus:${id}:${i + k}` }))) } });

async function researchText(env, chatId, text) {
  if (!env.STUDIO_DB) return sendMessage(env, chatId, "🧪 The research library is not connected to this bot yet.");
  const [, name, tail] = text.match(/^\/research([a-z]*)\s*([\s\S]*)$/i), cmd = name.toLowerCase(), rest = tail.trim();
  try {
    if (!cmd && !rest) {
      const [open] = await stAll(env, "SELECT id FROM research_sessions WHERE status='open' AND started>? LIMIT 1", rsNow() - 43200);
      const id = open?.id || `S${new Date(Date.now() + 19800000).toISOString().slice(0, 10).replaceAll("-", "")}-${await rsHash(String(Date.now()), 4)}`;
      if (!open) { await stRun(env, "UPDATE research_sessions SET status='closed',ended=? WHERE status='open'", rsNow()); await stRun(env, "INSERT OR IGNORE INTO research_sessions (id,objective,started) VALUES (?,?,?)", id, "Started in Telegram", rsNow()); }
      return await sendMessage(env, chatId, `🔎 Research session ${open ? "is open" : "started"}.\nSend: /research <link of a reel>\nThen rate it. More: /researchpending /researchhook /researchsearch /researchtoday /researchweekly /researchlibrary /researchtrend /researchstats /researchsuggest /researchfeedback /researchadd /researchresult`);
    }
    if (!cmd) {
      const found = rsLink(rest);
      if (!found) return await sendMessage(env, chatId, "I can only save the link of ONE reel or short from YouTube, Instagram or Facebook.");
      const id = "R" + await rsHash(found[1]);
      const n = await stRun(env, "INSERT OR IGNORE INTO research_refs (id,ref_key,platform,url,created,updated,session_id) VALUES (?,?,?,?,?,?,(SELECT id FROM research_sessions WHERE status='open' LIMIT 1))", id, found[1], found[0], found[1], rsNow(), rsNow());
      return await rsAskFocus(env, chatId, id, n === 1);
    }
    if (cmd === "add") {
      if (rest.startsWith("{")) {
        try { JSON.parse(rest); } catch { return await sendMessage(env, chatId, "This is not a complete research record. Long records: use the command line."); }
        await rsJob(env, "import", "", rest);
        return await sendMessage(env, chatId, "✅ Received. The next research run checks it and saves it.");
      }
      const [id, ...words] = rest.split(/\s+/), what = words.join(" ");
      if (!RS_ID.test(id || "") || what.length < 8) return await sendMessage(env, chatId, "Like this: /researchadd R1234567890ab The first picture already shows the missing person.\nA transcript: /researchadd R1234567890ab transcript: ...");
      if (!(await stAll(env, "SELECT 1 AS x FROM research_refs WHERE id=?", id)).length) return await sendMessage(env, chatId, "❌ I do not know this ID.");
      const script = what.match(/^transcript:\s*([\s\S]+)/i);
      await rsJob(env, script ? "transcript" : "observe", id, script ? script[1] : what);
      return await sendMessage(env, chatId, script ? "✅ Received. The transcript is read once and then deleted." : "✅ Saved with your next research run.");
    }
    if (cmd === "feedback") {
      const [id, ...pairs] = rest.split(/\s+/);
      if (!id) {
        const rows = await stAll(env, "SELECT id,url,ref_key FROM research_refs WHERE id NOT IN (SELECT ref_id FROM research_feedback WHERE name='interest') ORDER BY created DESC LIMIT 1");
        return rows[0] ? await sendMessage(env, chatId, `How interesting was it for you?\n${rows[0].url || rows[0].ref_key}`, rsScale(rows[0].id)) : await sendMessage(env, chatId, "Everything is rated. 👍");
      }
      if (!RS_ID.test(id) || !(await stAll(env, "SELECT 1 AS x FROM research_refs WHERE id=?", id)).length) return await sendMessage(env, chatId, "❌ I do not know this ID.");
      const rest2 = rest.slice(id.length).trim(), free = rest2.match(new RegExp(`(${RS_WORDS.join("|")})=([\\s\\S]+)$`));
      let n = 0;
      for (const p of (free ? rest2.slice(0, free.index) : rest2).split(/\s+/).filter(Boolean)) {
        const [k, v] = p.split("="), num = Number(v);
        if (RS_SCORES.includes(k) && v && num >= 0 && num <= 10) { await rsRate(env, id, k, num); n++; }
        else if (RS_YESNO.includes(k) && /^(yes|no)$/i.test(v || "")) { await rsRate(env, id, k, /^yes$/i.test(v) ? 1 : 0); n++; }
        else return await sendMessage(env, chatId, `I do not understand "${p.slice(0, 40)}". Example: /researchfeedback ${id} hook=9 story=6 next_episode=yes notes=The voice was too fast`);
      }
      if (free) { await rsRate(env, id, free[1], null, free[2].trim()); n++; }
      return await sendMessage(env, chatId, n ? `✅ ${n} answer(s) saved.` : "How interesting was it for you?", n ? {} : rsScale(id));
    }
    if (cmd === "result") {
      const names = ["retention_3s", "retention_10s", "avg_watch_seconds", "avg_percent", "completion", "replays", "views", "comments", "shares", "followers", "returning_viewers", "series_continuation"];
      const [story, part, platform, metric, value, more] = rest.split(/\s+/), num = Number(String(value || "").replace("%", ""));
      if (more || !/^[a-z0-9-]{3,40}$/.test(story || "") || !/^[1-8]$/.test(part || "") || !["facebook", "instagram", "youtube"].includes(platform) || !names.includes(metric) || !value || !(num >= 0)) {
        return await sendMessage(env, chatId, "Like this, exactly as the app shows it:\n/researchresult hor-261229-1a2b3c 2 instagram retention_10s 61\n(story, episode, platform, measure, number)\n\nMeasures: " + names.join(", ") + "\nNumbers of different platforms are never compared with each other, because every platform counts a play in its own way.");
      }
      const day = new Date(Date.now() + 19800000).toISOString().slice(0, 10);
      await rsJob(env, "result", "", JSON.stringify({ item: `${story}:${part}`, story, part: Number(part), platform, metric, value: num, day }));
      return await sendMessage(env, chatId, `✅ Noted for ${story}, episode ${part}. The next research run checks and saves it.`);
    }
    if (["search", "hook"].includes(cmd)) return cmd === "search" && !rest ? await sendMessage(env, chatId, "Like this: /researchsearch evidence object") : await rsShow(env, chatId, cmd, 0, rest);
    if (["today", "weekly", "library", "trend", "stats", "pending", "suggest"].includes(cmd)) return await rsShow(env, chatId, cmd);
    return await sendMessage(env, chatId, "🔎 /research [link] · /researchadd · /researchtoday · /researchweekly · /researchlibrary · /researchhook · /researchtrend · /researchfeedback · /researchstats · /researchpending · /researchsearch · /researchsuggest");
  } catch (err) {
    console.log("Research command error:", err.name);
    return sendMessage(env, chatId, "❌ The research store did not answer. Please try again.");
  }
}

const rsScale = (id) => ({ reply_markup: { inline_keyboard: [[1, 2, 3, 4, 5], [6, 7, 8, 9, 10]].map(r => r.map(n => ({ text: String(n), callback_data: `rs:rate:${id}:${n}` }))) } });

async function researchButton(env, cq) {
  const chatId = cq.message?.chat?.id, [, action, id, value] = String(cq.data).split(":"), n = Number(value);
  await tg(env, "answerCallbackQuery", { callback_query_id: cq.id });
  if (!env.STUDIO_DB || String(chatId) !== String(env.OWNER_CHAT_ID) || !/^\d{1,4}$/.test(value || "")) return;
  try {
    if (["library", "hook", "pending", "suggest"].includes(action) && id === "x") return await rsShow(env, chatId, action, n);
    if (!RS_ID.test(id || "")) return;
    const [ref] = await stAll(env, "SELECT id,status FROM research_refs WHERE id=?", id);
    if (!ref) return await sendMessage(env, chatId, "❌ I do not know this reference.");
    await tg(env, "editMessageReplyMarkup", { chat_id: chatId, message_id: cq.message.message_id, reply_markup: { inline_keyboard: [] } });
    if (action === "focus" && RS_FOCUS[n]) {
      await stRun(env, "UPDATE research_refs SET focus=?,updated=? WHERE id=?", RS_FOCUS[n].toLowerCase(), rsNow(), id);
      return await sendMessage(env, chatId, `👍 ${RS_FOCUS[n]}. How interesting was it for you (1 to 10)?`, rsScale(id));
    }
    if (action === "rate" && n >= 1 && n <= 10) {
      await rsRate(env, id, "interest", n);
      return await sendMessage(env, chatId, `Saved: ${n}/10. Would you watch the next episode?`, { reply_markup: { inline_keyboard: [[{ text: "Yes", callback_data: `rs:next:${id}:1` }, { text: "No", callback_data: `rs:next:${id}:0` }]] } });
    }
    if (action === "next" && n <= 1) {
      await rsRate(env, id, "next_episode", n);
      return await sendMessage(env, chatId, `Thank you. I cannot watch the reel myself. For the analysis send a screen recording in the research chat with Claude or ChatGPT, or here:\n/researchadd ${id} transcript: ...\n/researchadd ${id} what you noticed`);
    }
    if (action === "approve" || action === "reject") {
      const done = await stRun(env, "UPDATE research_refs SET status=?,updated=?,version=version+1 WHERE id=? AND status='analysed'", action === "approve" ? "approved" : "rejected", rsNow(), id);
      return await sendMessage(env, chatId, done ? (action === "approve" ? "✅ Approved. It counts as evidence now." : "❌ Rejected. It is not used.") : `Not possible now: it is "${ref.status}".`);
    }
  } catch (err) {
    console.log("Research button error:", err.name);
    return sendMessage(env, chatId, "❌ The research store did not answer. Please try again.");
  }
}

/* ---------------- GitHub (video studio) ---------------- */

async function triggerGitHub(env, eventType, clientPayload) {
  const res = await fetch(`https://api.github.com/repos/${env.GITHUB_REPO}/dispatches`, {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${env.GITHUB_TOKEN}`,
      "Accept": "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "rozekkahani-bot",
      "content-type": "application/json",
    },
    body: JSON.stringify({ event_type: eventType, client_payload: clientPayload }),
  });
  // GitHub answers 204 (no content) on success
  if (res.status !== 204) throw new Error(`GitHub ${res.status}: ${await res.text()}`);
}

function triggerVideo(env, story) {
  return triggerGitHub(env, "make-video", {
    id: story.id,
    title: titleOf(story.script),
    lang: story.lang,
    script: story.script,
  });
}
