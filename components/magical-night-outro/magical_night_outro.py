"""magical-night-outro: the permanent branded closing card of Dadi Ki Kahani.
Everything is drawn in code (no Gemini picture): midnight-blue gradient, golden stars, slow golden particles,
the real Facebook profile picture with a breathing warm glow, and the page name below it.
The only text on screen is the page name. The spoken closing line is audio only (no subtitles)."""
import json, os, random
HERE = os.path.dirname(os.path.abspath(__file__))
def load_config(path=None): return json.load(open(path or os.path.join(HERE, "config.json"), encoding="utf-8"))
def narration_text(): return open(os.path.join(HERE, "narration.txt"), encoding="utf-8").read().strip()
def duration_for(voice_seconds, cfg=None):
    t = (cfg or load_config())["timing"]; return round(t["voice_lead"] + voice_seconds + t["tail"], 3)
def voice_start(cfg=None): return (cfg or load_config())["timing"]["voice_lead"]
CSS = """
 * { margin:0; padding:0; box-sizing:border-box; }
 html, body { width:1080px; height:1920px; overflow:hidden; background:#000; }
 #mno { position:absolute; inset:0; overflow:hidden; opacity:0; }
 #sky { position:absolute; inset:0; }
 .star { position:absolute; border-radius:50%; background:#ffe9b0; }
 .mote { position:absolute; border-radius:50%; opacity:0;
   background:radial-gradient(circle, rgba(255,226,150,.95), rgba(255,210,110,.35) 45%, rgba(255,200,90,0) 72%); }
 #glow { position:absolute; border-radius:50%; opacity:0;
   background:radial-gradient(circle, rgba(255,205,110,.60) 0%, rgba(255,190,90,.28) 38%, rgba(255,170,70,0) 68%); }
 #pic { position:absolute; border-radius:50%; overflow:hidden; opacity:0;
   box-shadow:0 0 0 4px rgba(246,207,116,.55), 0 0 70px 14px rgba(255,200,100,.35); }
 #pic img { width:100%; height:100%; display:block; object-fit:cover; }
 #name { position:absolute; opacity:0; filter:drop-shadow(0 0 22px rgba(255,200,100,.55)); }
"""
def build_html(duration, out_html, cfg=None, audio=None, blend=False, gsap_src="assets/gsap.min.js", profile_src="assets/profile.png", name_src="assets/name.png"):
    """Standalone composition for HyperFrames. audio: optional dict(src, start, dur) of the closing narration."""
    c = cfg or load_config(); W, H = c["canvas"]["w"], c["canvas"]["h"]; col = c["colors"]
    P, N, G, T = c["profile"], c["page_name"], c["glow"], dict(c["timing"])
    if blend: T["fade_in"] = c["integration"]["blend_fade_in"]      # the sky is solid from frame 0 so the story scene can cross-fade into it
    r = random.Random(c["stars"]["seed"]); stars = []
    for i in range(c["stars"]["count"]):
        s = r.choice([2, 2, 3, 3, 4, 5]); stars.append(dict(x=r.uniform(10, W - 10), y=r.uniform(10, H - 10), s=s, o=r.uniform(.35, .95), d=r.uniform(2.2, 4.8), ph=r.uniform(0, 3)))
    r2 = random.Random(c["particles"]["seed"]); parts = []
    for i in range(c["particles"]["count"]):
        parts.append(dict(x=r2.uniform(40, W - 40), y=r2.uniform(500, H - 120), s=r2.uniform(14, 34), o=r2.uniform(.35, .75), dx=r2.uniform(-45, 45), rise=r2.uniform(.6, 1.0) * c["particles"]["rise_px"], at=r2.uniform(0, duration * .35)))
    star_html = "".join(f'<div class="star" id="st{i}" style="left:{s["x"]:.0f}px;top:{s["y"]:.0f}px;width:{s["s"]}px;height:{s["s"]}px;opacity:{s["o"]:.2f}"></div>' for i, s in enumerate(stars))
    mote_html = "".join(f'<div class="mote" id="mo{i}" style="left:{p["x"]:.0f}px;top:{p["y"]:.0f}px;width:{p["s"]:.0f}px;height:{p["s"]:.0f}px"></div>' for i, p in enumerate(parts))
    d = P["diameter"]; px = (W - d) / 2; py = P["center_y"] - d / 2; g = G["size"]; nw = N["width"]
    js = [f'tl.fromTo("#mno", {{opacity:0}}, {{opacity:1, duration:{T["fade_in"]}, ease:"power1.inOut"}}, 0);']
    for i, s in enumerate(stars):                                   # slow twinkle, finite repeats so the clock can be seeked
        n = max(1, int((duration - s["ph"]) / s["d"] / 2))
        js.append(f'tl.fromTo("#st{i}", {{opacity:{s["o"] * .35:.2f}}}, {{opacity:{s["o"]:.2f}, duration:{s["d"]:.2f}, ease:"sine.inOut", yoyo:true, repeat:{2 * n - 1}}}, {s["ph"]:.2f});')
    for i, p in enumerate(parts):
        life = duration - p["at"]
        js.append(f'tl.fromTo("#mo{i}", {{y:0, x:0}}, {{y:{-p["rise"]:.0f}, x:{p["dx"]:.0f}, duration:{life:.2f}, ease:"none"}}, {p["at"]:.2f});')
        js.append(f'tl.to("#mo{i}", {{opacity:{p["o"]:.2f}, duration:{min(2.0, life * .3):.2f}, ease:"sine.out"}}, {p["at"]:.2f});')
        js.append(f'tl.to("#mo{i}", {{opacity:0, duration:{min(2.0, life * .3):.2f}, ease:"sine.in"}}, {duration - T["fade_out"] - 0.3 - min(1.4, life * .2):.2f});')
    a0 = P["appear_at"]
    js.append(f'tl.fromTo("#glow", {{opacity:0, scale:.85}}, {{opacity:1, scale:1, duration:{P["appear_for"] + .6}, ease:"power2.out"}}, {a0});')
    nb = max(1, int((duration - a0 - P["appear_for"]) / G["breathe_seconds"] / 2))
    js.append(f'tl.to("#glow", {{scale:{1 + G["breathe_amount"]}, duration:{G["breathe_seconds"]}, ease:"sine.inOut", yoyo:true, repeat:{2 * nb - 1}}}, {a0 + P["appear_for"] + .6:.2f});')
    js.append(f'tl.fromTo("#pic", {{opacity:0, scale:{P["start_scale"]}}}, {{opacity:1, scale:1, duration:{P["appear_for"]}, ease:"power2.out"}}, {a0});')
    js.append(f'tl.fromTo("#name", {{opacity:0, y:14}}, {{opacity:1, y:0, duration:{N["appear_for"]}, ease:"power2.out"}}, {N["appear_at"]});')
    js.append(f'tl.to("#mno", {{opacity:0, duration:{T["fade_out"]}, ease:"power1.inOut"}}, {duration - T["fade_out"]:.3f});')
    aud = (f'<audio id="voice" class="clip" src="{audio["src"]}" data-start="{audio["start"]}" data-duration="{audio["dur"]}" data-has-audio="true" data-volume="{c["audio"]["voice_gain"]}"></audio>') if audio else ""
    html = f'''<!doctype html>
<html lang="hi" data-resolution="portrait"><head><meta charset="UTF-8" /><meta name="viewport" content="width={W}, height={H}" />
<script src="{gsap_src}"></script>
<style>{CSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{duration}" data-width="{W}" data-height="{H}" data-fps="{c["canvas"]["fps"]}">
 <div id="mno" data-layout-allow-overflow>
  <div id="sky" style="background:radial-gradient(ellipse 70% 38% at 50% 41%, rgba(70,60,140,.55), rgba(70,60,140,0) 70%), linear-gradient(180deg,{col["sky_top"]} 0%,{col["sky_mid"]} 48%,{col["sky_low"]} 72%,{col["sky_top"]} 100%)"></div>
  {star_html}{mote_html}
  <div id="glow" style="left:{(W - g) / 2:.0f}px;top:{P["center_y"] - g / 2:.0f}px;width:{g}px;height:{g}px" data-layout-allow-overflow></div>
  <div id="pic" style="left:{px:.0f}px;top:{py:.0f}px;width:{d}px;height:{d}px"><img src="{profile_src}" /></div>
  <img id="name" src="{name_src}" style="left:{(W - nw) / 2:.0f}px;top:{N["top"]}px;width:{nw}px;height:auto" />
 </div>{aud}
</div>
<script>
 window.__timelines = window.__timelines || {{}};
 const tl = gsap.timeline({{ paused: true }});
 {chr(10).join(" " + x for x in js)}
 window.__timelines["main"] = tl; tl.seek(0);
</script></body></html>'''
    open(out_html, "w", encoding="utf-8").write(html); return out_html
