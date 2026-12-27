// node tests/test_worker_evening.mjs  - simulates evenings with a fake Telegram, GitHub and storage
import fs from "fs"; import assert from "assert"; import crypto from "crypto";
const src=fs.readFileSync(new URL("../deploy/worker-next.js",import.meta.url),"utf8"); const W=(await import("data:text/javascript;base64,"+Buffer.from(src).toString("base64"))).default;
let kv,tg,gh,now; const RD=Date.now; Date.now=()=>now; const OD=Date; globalThis.Date=class extends OD{constructor(...a){a.length?super(...a):super(now)}static now(){return now}};
globalThis.fetch=async(u,o={})=>{u=String(u);const b=o.body?JSON.parse(o.body):{}; if(u.includes("api.telegram.org")){tg.push([u.split("/").pop(),b]);return new Response(JSON.stringify({ok:true,result:{message_id:7}}))} if(u.includes("api.github.com")){gh.push(b);return new Response(null,{status:204})} throw new Error("unexpected "+u)};
const env={BOT_TOKEN:"t",WEBHOOK_SECRET:"w",OWNER_CHAT_ID:"1",GITHUB_TOKEN:"g",GITHUB_REPO:"a/b",GEMINI_API_KEY:"k",STORIES:{get:async k=>kv.get(k)??null,put:async(k,v)=>{kv.set(k,v)},delete:async k=>{kv.delete(k)}}};
const jobs=[]; const ctx={waitUntil:p=>jobs.push(p)}; const settle=async()=>{while(jobs.length)await jobs.shift()}; const T=s=>OD.parse(s); const reset=()=>{kv=new Map([["autopilot","on"]]);tg=[];gh=[]};
const cron=async c=>W.scheduled({cron:c},env,ctx); const sig=crypto.createHash("sha256").update("t").digest("hex");
const ready=async(x,s=sig)=>{const r=await W.fetch(new Request("https://x/video-ready",{method:"POST",headers:{"X-Studio-Secret":s},body:JSON.stringify(x)}),env,ctx);await settle();return r.status};
const say=async t=>{await W.fetch(new Request("https://x/",{method:"POST",headers:{"X-Telegram-Bot-Api-Secret-Token":"w"},body:JSON.stringify({message:{text:t,chat:{id:1}}})}),env,ctx);await settle()};
const tap=async d=>{await W.fetch(new Request("https://x/",{method:"POST",headers:{"X-Telegram-Bot-Api-Secret-Token":"w"},body:JSON.stringify({callback_query:{id:"c",from:{id:1},data:d,message:{chat:{id:1},message_id:7}}})}),env,ctx);await settle()};
const start=async()=>{reset();now=T("2026-12-26T12:00:00Z");await cron("0 12 * * *");assert.equal(gh[0].event_type,"make-evening");return gh[0].client_payload.id};
const R=(id,x={})=>({id,run_id:"55",msg_id:7,title:"हवेली: Part 1",caption:"कैप्शन\nदूसरी लाइन #DadiKiKahani",hold:false,evening:true,...x});
let id=await start(); now=T("2026-12-26T12:15:00Z"); assert.equal(await ready(R(id)),200);
now=T("2026-12-26T13:29:30Z"); await cron("* * * * *"); assert.equal(gh.length,1,"must not post before 7 PM");
now=T("2026-12-26T13:30:20Z"); await cron("* * * * *"); assert.equal(gh[1].event_type,"post-evening"); assert.equal(gh[1].client_payload.run_id,"55"); assert.equal(gh[1].client_payload.caption,"कैप्शन\nदूसरी लाइन #DadiKiKahani"); assert.equal(gh[1].client_payload.title,"हवेली: Part 1");
now+=60000; await cron("* * * * *"); assert.equal(gh.length,2,"must post only once");
id=await start(); await ready(R(id)); await tap(`reject:${id}`); now=T("2026-12-26T14:00:00Z"); await cron("* * * * *"); assert.equal(gh.length,1,"rejected must not post");
id=await start(); await ready(R(id,{hold:true})); now=T("2026-12-26T14:00:00Z"); await cron("* * * * *"); assert.equal(gh.length,1,"failed check must wait"); await tap(`post:${id}:55`); assert.equal(gh[1].event_type,"post-evening");
id=await start(); await ready(R(id)); await tap(`post:${id}:55`); now=T("2026-12-26T13:31:00Z"); await cron("* * * * *"); assert.equal(gh.length,2,"Post now must not post again at 7");
id=await start(); kv.set("autopilot","off"); await ready(R(id)); now=T("2026-12-26T14:00:00Z"); await cron("* * * * *"); assert.equal(gh.length,1,"autopilot off waits");
id=await start(); assert.equal(await ready(R(id),"bad"),403); now=T("2026-12-26T15:00:00Z"); await ready(R(id)); await cron("* * * * *"); assert.equal(gh.length,1); now+=6*60000; await cron("* * * * *"); assert.equal(gh.length,2,"late video: 5 minutes to reject, then posts");
reset(); await say("/evening off"); await cron("0 12 * * *"); assert.equal(gh.length,0); await say("/evening skip"); assert.equal(gh[0].client_payload.skip,true); await say("/evening"); assert(tg.at(-1)[1].text.includes("OFF"));
// the morning flow is unchanged
reset(); now=T("2026-12-26T02:00:00Z"); kv.set("story:m1",JSON.stringify({id:"m1",lang:"hi",status:"approved",script:"TITLE: सुबह\nCAPTION: c"})); await ready({id:"m1",run_id:"9",msg_id:3}); now+=6*60000; await cron("* * * * *"); assert.equal(gh[0].event_type,"post-video");
// 27 Dec 2026: the morning story is made at 5:00 AM and posted at exactly 7:00 AM India time (1:30 UTC)
const day=()=>{reset();kv.set("story:d1",JSON.stringify({id:"d1",lang:"hi",source:"auto",postAt:T("2026-12-28T01:30:00Z"),status:"approved",script:"TITLE: सुबह\nCAPTION: c"}))};
day(); now=T("2026-12-28T00:45:00Z"); await ready({id:"d1",run_id:"9",msg_id:3}); assert(tg.at(-1)[1].text.includes("7:00 AM")); now=T("2026-12-28T01:28:50Z"); await cron("* * * * *"); assert.equal(gh.length,0,"not before 6:59"); now=T("2026-12-28T01:29:05Z"); await cron("* * * * *"); assert.equal(gh[0].event_type,"post-video"); now+=60000; await cron("* * * * *"); assert.equal(gh.length,1);
day(); now=T("2026-12-28T00:45:00Z"); await ready({id:"d1",run_id:"9",msg_id:3}); await tap("reject:d1"); now=T("2026-12-28T01:35:00Z"); await cron("* * * * *"); assert.equal(gh.length,0,"rejected morning story must not post");
day(); now=T("2026-12-28T01:40:00Z"); await ready({id:"d1",run_id:"9",msg_id:3}); now+=6*60000; await cron("* * * * *"); assert.equal(gh.length,1,"late morning video posts after 5 minutes");
day(); now=T("2026-12-28T00:45:00Z"); await ready({id:"d1",run_id:"9",msg_id:3}); await tap("post:d1:9"); now=T("2026-12-28T01:30:00Z"); await cron("* * * * *"); assert.equal(gh.length,1,"Post now, then nothing at 7");
// Gemini busy at 5:00: try again, and the story still gets 7:00 AM as its time
const real=globalThis.fetch; let busy=true; const SC="IDEA: i\nTITLE: नई कहानी\nHOOK: h\nCHARACTERS:\nA: 9-year-old boy, wearing red.\nSTYLE: s\nSHOT 1\nNarration: एक।\nImage prompt: x\nENDING: e\nCAPTION: c #DadiKiKahani";
globalThis.fetch=async(u,o)=>String(u).includes("generativelanguage")?(busy?new Response("busy",{status:503}):new Response(JSON.stringify({candidates:[{content:{parts:[{text:SC}]}}]}))):real(u,o); const ST=globalThis.setTimeout; globalThis.setTimeout=(f)=>ST(f,0);
reset(); now=T("2026-12-27T23:30:10Z"); await cron("30 23 * * *"); assert(kv.get("daily_retry"),"a retry is planned"); assert(![...kv.keys()].some(k=>k.startsWith("story:"))); busy=false; now+=5*60000; await cron("* * * * *"); assert(kv.get("daily_retry")); now+=6*60000; await cron("* * * * *"); assert(!kv.get("daily_retry"));
const st=[...kv.entries()].filter(([k])=>k.startsWith("story:")).map(([,v])=>JSON.parse(v)); assert.equal(st.length,1); assert.equal(st[0].postAt,T("2026-12-28T01:30:00Z"));
await cron("30 1 * * *"); assert.equal([...kv.keys()].filter(k=>k.startsWith("story:")).length,1,"the old 7:00 trigger must not make a second story");
console.log("worker: all evening and morning checks passed");
