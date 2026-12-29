// node tests/test_worker_studio.mjs  - the /story commands against a store that the Python studio really wrote
import fs from "fs"; import os from "os"; import path from "path"; import assert from "assert"; import { execFileSync } from "child_process"; import { DatabaseSync } from "node:sqlite";
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), ".."), dir = fs.mkdtempSync(path.join(os.tmpdir(), "studio-"));
execFileSync("python3", ["-m", "mystery.tests.make_studio_db", dir], { cwd: root, stdio: ["ignore", "ignore", "inherit"] });
const db = new DatabaseSync(path.join(dir, "studio.db"));
const D1 = { prepare: sql => ({ bind: (...a) => ({ all: async () => ({ results: db.prepare(sql).all(...a) }), run: async () => ({ meta: { changes: Number(db.prepare(sql).run(...a).changes) } }) }) }) };
const W = (await import("data:text/javascript;base64," + Buffer.from(fs.readFileSync(path.join(root, "deploy/worker-next.js"), "utf8")).toString("base64"))).default;
let kv = new Map(), tg = [], files = [], jobs = [];
globalThis.fetch = async (u, o = {}) => {
  u = String(u); assert(u.includes("api.telegram.org"), "the studio may only talk to Telegram, not " + u);
  if (o.body instanceof FormData) { files.push([o.body.get("chat_id"), await o.body.get("document").text()]); return new Response("{}"); }
  tg.push([u.split("/").pop(), JSON.parse(o.body)]); return new Response('{"ok":true,"result":{"message_id":1}}');
};
const env = { BOT_TOKEN: "t", WEBHOOK_SECRET: "w", OWNER_CHAT_ID: "1", STUDIO_DB: D1, STORIES: { get: async k => kv.get(k) ?? null, put: async (k, v) => { kv.set(k, v); }, delete: async k => { kv.delete(k); } } };
const send = async (body, e = env, secret = "w") => { const r = await W.fetch(new Request("https://x/", { method: "POST", headers: { "X-Telegram-Bot-Api-Secret-Token": secret }, body: JSON.stringify(body) }), e, { waitUntil: p => jobs.push(p) }); while (jobs.length) await jobs.shift(); return r.status; };
const say = (t, chat = 1, e = env) => send({ message: { text: t, chat: { id: chat } } }, e);
const tap = (d, from = 1, chat = 1) => send({ callback_query: { id: "c", from: { id: from }, data: d, message: { chat: { id: chat }, message_id: 7 } } });
const last = () => tg.filter(x => x[0] === "sendMessage").at(-1)[1], wishes = () => db.prepare("SELECT * FROM requests").all();
const by = s => db.prepare("SELECT * FROM stories WHERE status=? ORDER BY created").all(s), ready = by("ready")[0], [weak, broken] = by("rejected");
assert(ready && weak && broken);

// strangers get nothing
await say("/storyfinal", 2); assert(last().text.includes("private bot")); assert(!tg.some(x => JSON.stringify(x[1]).includes(ready.title)));
await tap(`st:approve:${weak.id}:${weak.version}`, 2); await tap(`st:approve:${weak.id}:${weak.version}`, 1, -55); assert.equal(await send({}, env, "bad"), 403); assert.equal(wishes().length, 0);
// reading
await say(`/storyreview ${ready.id}`); assert(/Groq: 72\/100[\s\S]*Solved:[\s\S]*Status: Approved/.test(last().text)); assert(last().reply_markup.inline_keyboard.flat().every(b => Buffer.byteLength(b.callback_data) <= 64)); assert(last().protect_content);
await say("/storyreview"); assert(last().text.includes(broken.id) || last().text.includes(weak.id), "stories that wait for the owner come first");
await say(`/storydraft ${ready.id}`); assert(last().text.startsWith("First draft by gemini")); await say(`/storyfinal ${ready.id}`); assert(last().text.startsWith("Version 2")); const more = last().reply_markup?.inline_keyboard[0].at(-1);
if (more) { await tap(more.callback_data); assert(last().text.includes("(2/")); }
await say(`/storycompare ${ready.id}`); assert(last().text.includes("Draft 1 → draft 2"));
await tap(`st:file:${ready.id}:${ready.version}`); assert(files[0][0] === "1" && files[0][1].includes("## Scores") && files[0][1].includes("## Episodes"));
await say("/storyqueue"); assert(last().text.includes("3 of 7 evenings")); await say("/storyhealth"); assert(last().text.includes("Next genre")); await say("/storyusage"); assert(last().text.includes("not available"));
await say("/storyreview nonsense"); assert(last().text.includes("not a story ID")); await say("/storyreview hor-000000-aaaaaa"); assert(last().text.includes("do not know")); await say("/storywhat"); assert(last().text.includes("/storyreview"));
// deciding: once, with a question before anything destructive, and never past a critical problem
await say(`/storyapprove ${broken.id}`); assert(last().text.includes("cannot skip")); assert.equal(wishes().length, 0);
await tap(`st:approve:${weak.id}:${weak.version}`); await tap(`st:approve:${weak.id}:${weak.version}`); assert.equal(wishes().length, 1); assert(last().text.includes("only once"));
await say(`/storyreject ${ready.id} more fear at the end`); assert.equal(wishes().length, 1, "asks first"); await tap(last().reply_markup.inline_keyboard[0][0].callback_data); assert.equal(wishes().at(-1).note, "more fear at the end");
await tap(`st:regenerate:${ready.id}:${ready.version}`); assert(last().text.includes("cannot be undone")); await tap(`st:no:${ready.id}:${ready.version}`); assert.equal(wishes().length, 2);
await tap(`st:regenerate!:${ready.id}:${ready.version - 1}`); assert(last().text.includes("button is old")); await tap(`st:retry:${ready.id}:${ready.version}`); assert(last().text.includes("Not possible")); await tap("st:drop:x:1"); await tap("st:approve:' OR 1=1:1"); assert.equal(wishes().length, 2);
// an evening nobody confirmed
const unclear = attempt => db.prepare("UPDATE episodes SET status='unclear',token='private-job-token',attempt_id=? WHERE story_id=? AND part=1").run(attempt, ready.id);
const buttons = () => last().reply_markup.inline_keyboard[0].map(b => b.callback_data);
const before = wishes().length;
unclear("a".repeat(24));
await say("/storyqueue");
const [oldPosted, oldNotPosted] = buttons();
unclear("b".repeat(24));
for (const stale of [oldPosted, oldNotPosted, `st:posted:${ready.id}:1`]) {
  await tap(stale);
  assert.equal(wishes().length, before);
}
await say("/storyqueue");
const [posted, notPosted] = buttons();
assert(Buffer.byteLength(notPosted) <= 64 && !notPosted.includes("private-job-token"));
await tap(notPosted);
await tap(posted);
assert.equal(wishes().length, before + 1);
assert.equal(wishes().at(-1).action, "notposted");
assert.equal(wishes().at(-1).id, `${ready.id}:out:1:${"b".repeat(24)}`);
// without the binding nothing changes for the live bot
const { STUDIO_DB, ...old } = env; await say("/storyreview", 1, old); assert(last().text.includes("not connected")); await say("/help", 1, old); assert(!last().text.includes("/storyreview") && last().text.includes("/evening"));
env.STUDIO_DB = { prepare: () => { throw new Error("secret detail"); } }; await say("/storyreview"); assert(last().text.includes("did not answer") && !last().text.includes("secret"));
db.close(); fs.rmSync(dir, { recursive: true }); console.log("worker: all story studio checks passed");
