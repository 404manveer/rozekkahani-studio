"""Writes the HyperFrames composition (index.html) for a whole story: one 3D scene per shot, the 3B scene changes
between shots, narration, whoosh/chime. Generalised from the 3B build_html3.py (any image size, any number of shots)."""
import json
TRANS = ["dolly", "cube", "whip", "bloom"]
CSS = """ * { margin:0; padding:0; box-sizing:border-box; }
 html, body { width:1080px; height:1920px; overflow:hidden; background:#000; }
 #stage { position:absolute; inset:0; perspective:1500px; perspective-origin:50% 50%; }
 .scene { position:absolute; inset:0; transform-style:preserve-3d; backface-visibility:hidden; }
 .rig { position:absolute; inset:0; transform-style:preserve-3d; transform-origin:50% 50%; }
 .card { position:absolute; inset:0; transform-style:preserve-3d; }
 .back { transform:translateZ(-140px) scale(1.0934); }
 .safe .back { transform:none; }
 .mid { transform:translateZ(0px); }
 .front { transform:translateZ(200px); pointer-events:none; }
 .cam { position:absolute; left:0; top:0; transform-origin:0 0; }
 .cam img, .lay { position:absolute; display:block; }
 .pw { position:absolute; left:0; top:0; }
 .mote { position:absolute; border-radius:50%; background:radial-gradient(circle, rgba(255,250,225,.95), rgba(255,240,200,0) 70%); }
 .glow { position:absolute; width:220px; height:220px; margin:-110px; border-radius:50%; opacity:0;
   background:radial-gradient(circle, rgba(255,240,140,.9), rgba(255,200,60,.35) 40%, rgba(255,180,40,0) 70%); mix-blend-mode:screen; }
 .vignette { position:absolute; inset:0; background:radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,.45) 100%); }
 #flash { position:absolute; inset:0; background:radial-gradient(circle at 50% 40%, #fff8dc, #ffd47a 45%, #ffb347 100%); opacity:0; z-index:50; }"""
def layer_controls(character, anchored=False):
    """The anchored profile preserves eye rigs only; no guessed hair or cloth anchors."""
    return dict(breathe=[] if anchored else character["breathe"],
                blink=character["blink"],
                rotate=[] if anchored else [dict(r) for r in character["rotate"]])

def build(shots, total, out_html, audio=(), fps=30):
    """shots: list of dict(name, t0, t1, W, H, plate, layers=[dict(src, place, kind, hop, approach)], keys, mode, trans_out, focus_px)."""
    sc, js = [], []
    for i, s in enumerate(shots):
        n = f"S{i}"; W, H = s["W"], s["H"]; pad = 0 if s.get("safe_framing") else round(0.127 * W)
        ovl = "".join(f'<img id="ov{i}_{k}" src="{o["src"]}" style="position:absolute;left:{o["x"]}px;top:{o["y"]}px;width:{o["w"]}px;height:{o["h"]}px;opacity:0" />'
                      for k, o in enumerate(s.get("overlays", [])))
        for k, o in enumerate(s.get("overlays", [])):
            js.append(f'tl.fromTo("#ov{i}_{k}", {{ opacity: 0, y: {o.get("rise", 30)}, scale: {o.get("pop", 1)} }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.7, ease: "power2.out", immediateRender: false }}, {round(s["t0"] + o["t"], 3)});')
        lay = ""
        if s["mode"] == "animated":
            for j, L in enumerate(s["layers"]):
                p = L["place"]; d = round(s["t1"] - s["t0"], 3)
                v = (f'<video id="v{i}_{j}" class="lay" muted src="{L["src"]}" data-start="{s["t0"]}" data-duration="{d}" data-media-start="0" '
                     f'style="left:{p["x"]}px;top:{p["y"]}px;width:{p["w"]}px;height:{p["h"]}px"></video>')
                ox, oy = L.get("origin", (p["x"] + p["w"] / 2, p["y"] + p["h"]))
                lay += f'<div id="pw{i}_{j}" class="pw" style="width:{W}px;height:{H}px;transform-origin:{ox:.0f}px {oy:.0f}px">{v}</div>'
        fx, fy = s.get("focus_px", (W / 2, H * 0.4))
        lay += f'<div id="glow{i}" class="glow" style="left:{fx:.0f}px;top:{fy:.0f}px" data-layout-allow-overflow></div>'
        sc.append(f'''
  <div id="{n}" class="scene{" safe" if s.get("safe_framing") else ""}" style="opacity:{1 if i == 0 else 0}" data-layout-allow-overflow>
    <div id="R{i}" class="rig" data-layout-allow-overflow>
      <div class="card back" data-layout-allow-overflow><div id="CP{i}" class="cam" style="width:{W}px;height:{H}px" data-layout-allow-overflow><img class="plate" src="{s["plate"]}" style="left:-{pad}px;top:-{pad}px;width:{W + 2 * pad}px;height:{H + 2 * pad}px" /></div></div>
      <div class="card mid" data-layout-allow-overflow><div id="C{i}" class="cam" style="width:{W}px;height:{H}px" data-layout-allow-overflow>{lay}</div></div>
      <div id="M{i}" class="card front" data-layout-allow-overflow></div>
    </div>
    <div class="vignette"></div>{ovl}
  </div>''')
        moves = [dict(j=j, hop=L.get("hop", False), dx=L.get("approach", 0)) for j, L in enumerate(s["layers"])] if s["mode"] == "animated" and not s.get("anchored") else []
        js.append(f'segment({i}, {s["t0"]}, {s["t1"]}, {json.dumps(s["keys"])}, {json.dumps(moves)}, {W}, {H}, {json.dumps(s.get("safe_framing", False))}, {json.dumps(s.get("anchored", False))});')
    tr = [(s["trans_out"], round(shots[i + 1]["t0"], 3), round(s["t1"], 3)) for i, s in enumerate(shots[:-1])]
    # no whoosh / chime: scene changes are silent (owner request, 2026-12-23)
    sfx = ""
    sfx += "".join(f'<audio id="n{i}" class="clip" src="{a["src"]}" data-start="{a["start"]}" data-duration="{a["dur"]}" data-has-audio="true" data-volume="1"></audio>' for i, a in enumerate(audio))
    html = f'''<!doctype html>
<html lang="hi" data-resolution="portrait"><head><meta charset="UTF-8" /><meta name="viewport" content="width=1080, height=1920" />
<script src="assets/gsap.min.js"></script>
<style>
{CSS}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1920" data-fps="{fps}">
 <div id="stage" data-layout-allow-overflow>{"".join(sc)}</div>
 <div id="flash"></div>{sfx}
</div>
<script>
 window.__timelines = window.__timelines || {{}};
 const tl = gsap.timeline({{ paused: true }});
 let seed = 11; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
 function cam(el, keys) {{
   const pos = k => ({{ x: 540 - k.fx * k.S, y: 960 - k.fy * k.S, scale: k.S }});
   tl.set(el, pos(keys[0]), keys[0].t);
   for (let i = 1; i < keys.length; i++) tl.to(el, {{ ...pos(keys[i]), duration: keys[i].t - keys[i-1].t, ease: "sine.inOut" }}, keys[i-1].t);
 }}
 function motes(host, n, box, t0, t1) {{
   const h = document.getElementById(host);
   for (let i = 0; i < n; i++) {{
     const d = document.createElement("div"); d.className = "mote"; const s = 8 + rnd() * 18;
     d.style.width = d.style.height = s + "px"; d.style.left = (box[0] + rnd() * (box[2]-box[0])) + "px"; d.style.top = (box[1] + rnd() * (box[3]-box[1])) + "px";
     h.appendChild(d);
     tl.fromTo(d, {{ y: 0, x: 0, opacity: 0 }}, {{ y: -(100 + rnd()*180), x: (rnd()-0.5)*90, opacity: 0.3 + rnd()*0.5, duration: t1 - t0, ease: "none" }}, t0);
   }}
 }}
 function segment(i, t0, t1, K, moves, W, H, safe, anchored) {{
   const d = t1 - t0, side = i % 2 ? 1 : -1;
   if (!safe) tl.fromTo("#R" + i, {{ rotationY: 2.5 * side, rotationX: 1, z: 0 }}, {{ rotationY: -2 * side, rotationX: -0.8, z: 110, duration: d, ease: "sine.inOut" }}, t0);
   cam("#C" + i, K); cam("#CP" + i, K);
   moves.forEach(m => {{
     const pw = "#pw" + i + "_" + m.j;
     if (m.dx) tl.to(pw, {{ x: m.dx, duration: Math.min(2.2, d * 0.4), ease: "sine.inOut" }}, t0 + d * 0.25);
     if (m.hop) {{
       const n = Math.max(2, Math.floor(Math.min(2.2, d * 0.4) / 0.52));
       for (let k = 0; k < n; k++) {{
         const a = t0 + d * 0.25 + k * 0.52;
         tl.to(pw, {{ y: -16, scaleY: 1.05, scaleX: 0.97, duration: 0.24, ease: "sine.out" }}, a);
         tl.to(pw, {{ y: 0, scaleY: 0.95, scaleX: 1.04, duration: 0.2, ease: "sine.in" }}, a + 0.24);
         tl.to(pw, {{ scaleY: 1, scaleX: 1, duration: 0.08 }}, a + 0.44);
       }}
     }} else {{
       tl.to(pw, {{ y: -5, duration: 0.9, ease: "sine.inOut", yoyo: true, repeat: Math.max(1, Math.floor(d / 0.9) - 1) }}, t0);
     }}
   }});
   if (!anchored) motes("M" + i, 24, [80, 100, 1000, 1500], t0, t1);
 }}
 {" ".join(js)}
 const T = {json.dumps(tr)};
 T.forEach((tr, i) => {{
   const [kind, a, b] = tr, out = "#S" + i, inn = "#S" + (i + 1), d = b - a;
   if (kind == "fade") {{
     tl.to(out, {{ opacity: 0, duration: d, ease: "none" }}, a);
     tl.fromTo(inn, {{ opacity: 0 }}, {{ opacity: 1, duration: d, ease: "none", immediateRender: false }}, a);
   }} else if (kind == "dolly") {{
     tl.to("#R" + i, {{ z: 1250, duration: d, ease: "power2.in" }}, a);
     tl.to(out, {{ opacity: 0, duration: d*0.45, ease: "none" }}, a + d*0.55);
     tl.fromTo(inn, {{ opacity: 0, z: -260, scale: 1.22 }}, {{ opacity: 1, z: 0, scale: 1, duration: d, ease: "power2.out", immediateRender: false }}, a + d*0.35);
   }} else if (kind == "cube") {{
     tl.set([out, inn], {{ transformOrigin: "50% 50% -540px" }}, a);
     tl.fromTo(out, {{ rotationY: 0 }}, {{ rotationY: -90, duration: d, ease: "power2.inOut", immediateRender: false }}, a);
     tl.fromTo(inn, {{ rotationY: 90, opacity: 1 }}, {{ rotationY: 0, duration: d, ease: "power2.inOut", immediateRender: false }}, a);
     tl.set(out, {{ opacity: 0 }}, b);
   }} else if (kind == "whip") {{
     tl.to(out, {{ x: -1200, filter: "blur(18px)", duration: d*0.6, ease: "power3.in" }}, a);
     tl.set(out, {{ opacity: 0 }}, a + d*0.6);
     tl.fromTo(inn, {{ x: 1200, opacity: 1, filter: "blur(18px)" }}, {{ x: 0, filter: "blur(0px)", duration: d*0.6, ease: "power3.out", immediateRender: false }}, a + d*0.4);
   }} else {{
     tl.fromTo("#glow" + i, {{ opacity: 0, scale: 1 }}, {{ scale: 9, opacity: 1, duration: d*0.5, ease: "power2.in", immediateRender: false }}, a);
     tl.to("#flash", {{ opacity: 1, duration: d*0.45, ease: "power2.in" }}, a + d*0.1);
     tl.set(out, {{ opacity: 0 }}, a + d*0.55); tl.set(inn, {{ opacity: 1 }}, a + d*0.55);
     tl.to("#flash", {{ opacity: 0, duration: d*0.6, ease: "power2.out" }}, a + d*0.55);
   }}
 }});
 window.__timelines["main"] = tl; tl.seek(0);
</script></body></html>'''
    open(out_html, "w").write(html)
