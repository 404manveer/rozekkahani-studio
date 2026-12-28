// node tests/test_worker_research.mjs  - the /research commands against the database that Python makes
import fs from "fs"; import os from "os"; import path from "path"; import assert from "assert"; import { execFileSync } from "child_process"; import { DatabaseSync } from "node:sqlite";
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), ".."), dir = fs.mkdtempSync(path.join(os.tmpdir(), "research-")), file = path.join(dir, "r.db");
const py = (...a) => execFileSync("python3", ["-m", "research_engine", ...a], { cwd: root, env: { ...process.env, RESEARCH_DB: file, STUDIO_D1_ID: "", GROQ_API_KEY: "", GEMINI_API_KEY: "" }, encoding: "utf8" });
py("status");
const db = new DatabaseSync(file); db.exec("PRAGMA busy_timeout=5000");
const D1 = { prepare: sql => ({ bind: (...a) => ({ all: async () => ({ results: db.prepare(sql).all(...a) }), run: async () => ({ meta: { changes: Number(db.prepare(sql).run(...a).changes) } }) }) }) };
const W = (await import("data:text/javascript;base64," + Buffer.from(fs.readFileSync(path.join(root, "deploy/worker-next.js"), "utf8")).toString("base64"))).default;
let tg = [], jobs = [];
globalThis.fetch = async (u, o = {}) => { assert(String(u).includes("api.telegram.org"), "the bot may not open links: " + u); tg.push([String(u).split("/").pop(), JSON.parse(o.body)]); return new Response('{"ok":true,"result":{"message_id":1}}'); };
const env = { BOT_TOKEN: "t", WEBHOOK_SECRET: "w", OWNER_CHAT_ID: "1", STUDIO_DB: D1, STORIES: { get: async () => null, put: async () => {}, delete: async () => {} } };
const send = async (body, e = env) => { await W.fetch(new Request("https://x/", { method: "POST", headers: { "X-Telegram-Bot-Api-Secret-Token": "w" }, body: JSON.stringify(body) }), e, { waitUntil: p => jobs.push(p) }); while (jobs.length) await jobs.shift(); };
const say = (t, chat = 1, e = env) => send({ message: { text: t, chat: { id: chat } } }, e), tap = (d, from = 1, chat = 1) => send({ callback_query: { id: "c", from: { id: from }, data: d, message: { chat: { id: chat }, message_id: 7 } } });
const last = () => tg.filter(x => x[0] === "sendMessage").at(-1)[1], all = sql => db.prepare(sql).all(), keys = () => last().reply_markup.inline_keyboard.flat();
// links: exactly the same answers as Python
const links = JSON.parse(fs.readFileSync(path.join(root, "research_engine/tests/links.json"), "utf8"));
for (const [link, want] of links.good) { await say("/research " + link); assert.equal(all("SELECT url FROM research_refs ORDER BY rowid DESC").some(r => r.url === want), true, link); }
const n = all("SELECT * FROM research_refs").length; assert.equal(n, new Set(links.good.map(x => x[1])).size);
for (const link of links.bad.filter(Boolean)) await say("/research " + link); assert.equal(all("SELECT * FROM research_refs").length, n, "bad links are not saved");
const id = all("SELECT id FROM research_refs WHERE url LIKE '%abcDEF12%'")[0].id; assert(py("add", "https://youtu.be/abcDEF12_-3").includes(id + " was already there"), "both sides give the same ID");
// strangers
const before = JSON.stringify(all("SELECT * FROM research_feedback")); await say("/researchlibrary", 2); assert(last().text.includes("private bot")); await tap(`rs:rate:${id}:9`, 2); await tap(`rs:rate:${id}:9`, 1, -9); assert.equal(JSON.stringify(all("SELECT * FROM research_feedback")), before);
// the short way: link, focus, rating
await say("/research"); assert(last().text.includes("session started")); await say("/research"); assert(last().text.includes("is open")); await say("/research https://youtu.be/abcDEF12_-3"); assert(last().text.includes("already know")); assert.equal(keys().length, 9); assert(keys().every(b => Buffer.byteLength(b.callback_data) <= 64));
await tap(keys()[1].callback_data); assert.equal(all(`SELECT focus FROM research_refs WHERE id='${id}'`)[0].focus, "opening hook"); await tap(keys()[8].callback_data); await tap(keys()[0].callback_data); assert(last().text.includes("cannot watch"));
assert.deepEqual(all(`SELECT name,score FROM research_feedback WHERE ref_id='${id}' ORDER BY name`).map(r => [r.name, r.score]), [["interest", 9], ["next_episode", 1]]);
await say(`/researchfeedback ${id} hook=8 would_share=no notes=आवाज़ बहुत तेज़ थी`); assert(last().text.includes("3 answer")); await say(`/researchfeedback ${id} hook=11`); assert(last().text.includes("do not understand")); await say("/researchfeedback"); assert(last().text.includes("How interesting"));
// observations, records and transcripts wait for the research run, once
await say(`/researchadd ${id} The first picture already shows the ghost.`); await say(`/researchadd ${id} The first picture already shows the ghost.`); assert.equal(all("SELECT * FROM research_jobs").length, 1); await say("/researchadd nonsense"); assert(last().text.includes("Like this"));
const rec = { schema: 1, reference: { url: "https://youtu.be/abcDEF12_-3", language: "hindi", genre: "horror", method: "watched_in_browser", permission: "public_viewing" }, available: { video: true, audio: false, transcript: false, screenshots: false }, observations: [{ area: "hook", origin: "fact", text: "A test picture of a door", evidence: "video", confidence: "high" }], techniques: [{ id: "HOOK_029", confidence: "medium" }] };
await say("/researchadd " + JSON.stringify(rec)); await say("/researchadd {broken"); assert(last().text.includes("not a complete")); py("jobs"); assert.equal(all("SELECT * FROM research_jobs WHERE state='done'").length, 2); assert.equal(all(`SELECT status FROM research_refs WHERE id='${id}'`)[0].status, "analysed");
await say("/researchpending"); await tap(keys().find(b => b.callback_data.includes("approve")).callback_data); await tap(`rs:approve:${id}:0`); assert(last().text.includes("Not possible now")); py("jobs"); assert.equal(all("SELECT status FROM research_techniques WHERE id='HOOK_029'")[0].status, "observed");
// reading
await say("/researchlibrary"); assert(last().text.includes("(1/")); await tap(keys().at(-1).callback_data); assert(last().text.includes("(2/")); await say("/researchhook door"); assert(last().text.includes("locked place")); await say("/researchsearch सुराग"); assert(last().text.includes("Hidden clue")); await say("/researchsearch"); assert(last().text.includes("Like this")); await say("/researchtrend"); assert(last().text.includes("not what is popular")); await say("/researchstats"); assert(last().text.includes("Techniques: 93")); await say("/researchsuggest"); assert(last().text.includes("Nothing yet")); await say("/researchweekly"); assert(last().text.includes("no weekly report")); py("report", "weekly"); await say("/researchweekly"); assert(last().text.includes("Not enough research")); await say("/researchfoo"); assert(last().text.includes("/researchsearch"));
for (const bad of ["rs:rate:R000000000000:5", "rs:rate:' OR 1=1:5", `rs:drop:${id}:1`, `rs:rate:${id}:99`, `rs:focus:${id}:77`, "rs:"]) await tap(bad); assert.equal(all(`SELECT score FROM research_feedback WHERE ref_id='${id}' AND name='interest'`)[0].score, 9);
// switched off without the binding, quiet about errors
const { STUDIO_DB, ...old } = env; await say("/research https://youtu.be/abcDEF12_-3", 1, old); assert(last().text.includes("not connected")); env.STUDIO_DB = { prepare: () => { throw new Error("secret detail"); } }; await say("/researchstats"); assert(last().text.includes("did not answer") && !last().text.includes("secret"));
db.close(); fs.rmSync(dir, { recursive: true }); console.log("worker: all research checks passed");
