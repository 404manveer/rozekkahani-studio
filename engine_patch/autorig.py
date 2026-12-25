"""Shot analysis with no human step: find characters, cut them out, fill the background, choose each character's
rig points (from MediaPipe for people, Gemini for animals and missed faces, or body-only motion as the safe default).
Writes into out_dir: plate.png, <id>.png (RGBA layer), rigs.json, overlay.png (what was found, for a quick look)."""
import json, math, os, cv2, numpy as np
from . import seg, faces as F, gemini, validate as V
def _soft(m, r=1.4): return cv2.GaussianBlur(m, (0, 0), r)
def _largest(mask):
    n, l, st, _ = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8))
    if n < 2: return mask * 0
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); return np.where(l == k, 255, 0).astype(np.uint8)
def _fill_holes(m):
    ff = m.copy(); fm = np.zeros((m.shape[0] + 2, m.shape[1] + 2), np.uint8); cv2.floodFill(ff, fm, (0, 0), 255)
    return m | cv2.bitwise_not(ff)
def _solidity(m):
    cs, _ = cv2.findContours((m > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cs, key=cv2.contourArea); h = cv2.convexHull(c); return cv2.contourArea(c) / max(cv2.contourArea(h), 1)
def plate_fill(img, hole):
    """Background behind the characters: Fourier-based inpainting (opencv-contrib xphoto, FSR_FAST) at half size."""
    H, W = img.shape[:2]; s = cv2.resize(img, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    hs = cv2.resize(hole, (W // 2, H // 2), interpolation=cv2.INTER_NEAREST)
    p = np.zeros_like(s); cv2.xphoto.inpaint(s, 255 - hs, p, cv2.xphoto.INPAINT_FSR_FAST)
    p = cv2.resize(p, (W, H), interpolation=cv2.INTER_CUBIC)
    return np.where(hole[..., None] > 0, p, img)

def heuristic_animal(img, comp):
    """Deterministic rig for an animal when Gemini cannot be reached (it is often busy). Returns a Gemini-style dict or None.
    Head = the upper part of the body, eyes = the two biggest dark round spots in the head, tail = a thin part that sticks out
    of the lower body, away from the head. Anything it cannot find is left out (no blink / no wag), never invented."""
    H, W = img.shape[:2]; m = (comp > 0).astype(np.uint8) * 255; x, y, w, h = cv2.boundingRect(m)
    if w < 40 or h < 40: return None
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    ys, xs = np.nonzero(m); top = ys < y + 0.42 * h
    hx, hy = float(xs[top].mean()), float(ys[top].mean()); hr = 0.27 * max(w, h)
    hb = (hx - hr * 1.15, hy - hr * 0.9, hx + hr * 1.15, hy + hr * 1.0)            # head box (x1,y1,x2,y2)
    hm = np.zeros((H, W), np.uint8); cv2.ellipse(hm, (int(hx), int(hy)), (int(hr * 1.1), int(hr * 0.95)), 0, 0, 360, 255, -1)
    zone = (hm > 0) & (m > 0); dark = (g < np.percentile(g[zone], 12)) & zone if zone.any() else zone
    n, lab, st, cen = cv2.connectedComponentsWithStats(dark.astype(np.uint8))
    blobs = sorted([(st[i, cv2.CC_STAT_AREA], cen[i]) for i in range(1, n) if 0.0008 * hr * hr * 40 < st[i, cv2.CC_STAT_AREA] < 0.12 * hr * hr * 3.14], key=lambda t: -t[0])[:2]
    eyes = [tuple(map(float, b[1])) for b in blobs]
    if len(eyes) == 2 and not (0.25 * hr <= np.hypot(eyes[0][0] - eyes[1][0], eyes[0][1] - eyes[1][1]) <= 1.6 * hr): eyes = eyes[:1]
    esz = float(np.sqrt(blobs[0][0] / np.pi) * 2) if blobs else 12.0
    # tail: what an opening removes from the lower body, outside the head zone
    body = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(9, int(0.09 * w)),) * 2))
    rest = cv2.bitwise_and(m, cv2.bitwise_not(cv2.dilate(body, np.ones((5, 5), np.uint8)))); rest[hm > 0] = 0; rest[: int(y + 0.45 * h)] = 0
    rest = cv2.morphologyEx(rest, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); tb = tt = None
    nr, lr, sr, _ = cv2.connectedComponentsWithStats(rest)
    cands = [k for k in range(1, nr) if sr[k, cv2.CC_STAT_AREA] > 0.0015 * w * h and max(sr[k, cv2.CC_STAT_WIDTH], sr[k, cv2.CC_STAT_HEIGHT]) > 0.12 * max(w, h)]
    if cands:
        k = max(cands, key=lambda k: sr[k, cv2.CC_STAT_AREA]); py, px = np.nonzero(lr == k)
        d = np.hypot(px - hx, py - hy); tt = (float(px[d.argmax()]), float(py[d.argmax()]))
        bd = cv2.dilate(body, np.ones((5, 5), np.uint8)); by_, bx_ = np.nonzero((bd > 0) & (cv2.dilate((lr == k).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0))
        if len(bx_): i = int(np.argmin(np.hypot(bx_ - tt[0], by_ - tt[1]))); tb = (float(bx_[i]), float(by_[i]))
    return dict(label="animal", kind="animal", box=(x, y, x + w, y + h), mask=m, head_box=hb, eyes=eyes, eye_size=esz, neck=(hx, hy + hr * 0.9), tail_base=tb, tail_tip=tt, facing="front")
def analyze(img_path, out_dir, use_gemini=True, seed=0, expect_animals=0):
    os.makedirs(out_dir, exist_ok=True); img = cv2.imread(img_path); H, W = img.shape[:2]
    rng = np.random.default_rng(seed); log = []
    # two general cut-out models (each tends to keep only the most eye-catching subject, so together they miss less)
    a_any = np.maximum(seg.alpha(img, "isnet-anime.onnx"), seg.alpha(img, "isnet-general-use.onnx"))
    a_hum = seg.alpha(img, "u2net_human_seg.onnx")
    faces = [f for f in F.detect(img)]
    n, lab, st, _ = cv2.connectedComponentsWithStats((a_any > 128).astype(np.uint8))
    comps = [np.where(lab == i, 255, 0).astype(np.uint8) for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > 0.008 * H * W]
    chars = []; leftovers = []; used_faces = set()
    for comp in comps:
        big = cv2.dilate(comp, np.ones((31, 31), np.uint8)); hit = None
        for k, f in enumerate(faces):
            mid = (f["eyes"][0]["c"] + f["eyes"][1]["c"]) / 2
            if k not in used_faces and big[int(mid[1]), int(mid[0])] > 0: hit = k; break
        if hit is None: leftovers.append(comp); continue
        used_faces.add(hit); f = faces[hit]
        hm = _fill_holes(_largest(np.where((a_hum > 128) & (big > 0), 255, 0).astype(np.uint8)))
        if hm.sum() < 0.4 * comp.sum(): hm = comp            # human model missed: keep the general cut-out
        ok, why = V.check_human(img, f, hm); log.append(f"face {hit}: {why}")
        if not ok: leftovers.append(comp); continue
        rest = np.where((comp > 0) & (cv2.dilate(hm, np.ones((21, 21), np.uint8)) == 0), 255, 0).astype(np.uint8)
        rest = cv2.morphologyEx(rest, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
        near = cv2.dilate(hm, np.ones((41, 41), np.uint8)); soft_a = np.minimum(a_hum, hm)
        nr, lr, sr, _ = cv2.connectedComponentsWithStats(rest)
        for k in range(1, nr):
            piece = np.where(lr == k, 255, 0).astype(np.uint8); pa = sr[k, cv2.CC_STAT_AREA]
            if (piece & near).any() and pa < 0.3 * (hm > 0).sum():        # hair, a ponytail, a bag: part of this person
                hm = hm | piece; soft_a = np.maximum(soft_a, np.minimum(a_any, piece))
            elif pa > 0.008 * H * W: leftovers.append(piece)
        soft_a = np.maximum(soft_a, cv2.erode(hm, np.ones((9, 9), np.uint8)))      # keep the solid inside of a person fully opaque (no see-through boy)
        chars.append(dict(kind="human", src="mediapipe", mask=hm, alpha=soft_a, face=f))
    # anything else: Gemini (if a key is set), else accept only compact, free-standing shapes as body-only characters
    gem = gemini.characters(img) if (use_gemini and leftovers) else None
    for comp in leftovers:
        cand = None
        if gem:
            best = max(gem, key=lambda g: V.iou(g["mask"], comp) if g["mask"] is not None else 0)
            ok, why = V.check_gemini(img, best, comp); log.append(f"gemini '{best['label']}': {why}")
            if ok: cand = dict(kind=best["kind"], src="gemini", g=best)
        area = comp.sum() / 255 / (H * W); b = V.borders(comp); sol = _solidity(comp)
        x, y, w, h = cv2.boundingRect(comp)
        if cand is None and expect_animals > 0 and 0.01 <= comp.sum() / 255 / (H * W) <= 0.45 and V.borders(comp) <= 2:
            hg = heuristic_animal(img, comp)          # the plan says an animal is in this shot and Gemini gave no answer
            if hg is not None:
                cand = dict(kind="animal", src="heuristic", g=hg); expect_animals -= 1
                log.append(f"heuristic animal rig at {x},{y} {w}x{h}: {len(hg['eyes'])} eye(s), tail {'found' if hg['tail_tip'] else 'not found'}")
        if cand is None:
            # No living character was confirmed (Gemini busy, or the shape is an object such as a shoe or a box): leave it in the
            # picture, still. An object must never be animated as if it were a character (rule: no movement without a reason).
            log.append(f"shape at {x},{y} {w}x{h}: not confirmed as a character -> left still in the background (area {area:.3f}, borders {b}, solidity {sol:.2f})"); continue
        m = _fill_holes(comp)
        # the cut-out model can give a pale animal a weak (see-through) alpha: keep the solid inside of the mask fully opaque
        core = cv2.erode(m, np.ones((9, 9), np.uint8))
        cand.update(mask=m, alpha=np.maximum(np.minimum(a_any, cv2.dilate(m, np.ones((3, 3), np.uint8))), core)); chars.append(cand)
    # plate + layers
    hole = np.zeros((H, W), np.uint8)
    for c in chars: hole |= c["mask"]
    hole = cv2.dilate(hole, np.ones((15, 15), np.uint8))
    plate = plate_fill(img, hole) if chars else img.copy()
    cv2.imwrite(os.path.join(out_dir, "plate.png"), plate)
    rigs = []
    for i, c in enumerate(chars):
        cid = f"c{i}"; cv2.imwrite(os.path.join(out_dir, cid + ".png"), np.dstack([img, _soft(c["alpha"], 1.2)]))
        others = [o for o in chars if o is not c]
        rigs.append(make_rig(c, others, W, H, cid, rng))
    meta = dict(image=os.path.abspath(img_path), W=W, H=H, chars=rigs, log=log,
                plate_ghost=[float(np.abs(plate.astype(np.int16) - img.astype(np.int16))[c["mask"] > 0].mean()) for c in chars])
    json.dump(meta, open(os.path.join(out_dir, "rigs.json"), "w"), indent=1)
    cv2.imwrite(os.path.join(out_dir, "overlay.png"), overlay(img, chars, rigs))
    return meta
def _centroid(m):
    ys, xs = np.nonzero(m); return float(xs.mean()), float(ys.mean())
def make_rig(c, others, W, H, cid, rng):
    """Rig in the anim_layer format (x as fraction of width, y as fraction of height, radii as fraction of width)."""
    nx = lambda p: [round(float(p[0]) / W, 4), round(float(p[1]) / H, 4)]; nr = lambda r: round(float(r) / W, 4)
    m = c["mask"]; ys, xs = np.nonzero(m); bottom = (float(xs[ys > ys.max() - 6].mean()), float(ys.max()))
    cx, cy = _centroid(m); bw = xs.max() - xs.min()
    other_x = min((_centroid(o["mask"])[0] for o in others), key=lambda ox: abs(ox - cx), default=None)
    look = 0 if other_x is None else (-1 if other_x > cx else 1)
    r = dict(id=cid, kind=c["kind"], src=c["src"], box=[int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
             rotate=[{"pivot": nx(bottom), "region": nx((cx, cy)), "radius": 1, "rigid": True, "degrees": 1.0,
                      "period": float(rng.uniform(3.0, 3.6)), "phase": float(rng.uniform(0, 3))}], blink=[], breathe=[])
    head = None
    if c["kind"] == "human" and c.get("face") is not None:      # a person found by Gemini has no MediaPipe face: handled below
        f = c["face"]; head = dict(c=f["head_c"], r=f["head_r"], neck=f["neck"])
        chest = f["chin"] - f["up"] * f["face_h"] * 1.1
        if m[int(min(max(chest[1], 0), H - 1)), int(min(max(chest[0], 0), W - 1))] == 0: chest = np.array([cx, cy])
        r["breathe"].append({"center": nx(chest), "radius": nr(min(f["face_w"] * 0.95, 0.16 * W)), "amount": 0.013, "period": 3.0})
        for e in f["eyes"]:
            ew = e["w"] * 1.4; eh = max(e["h"] * 1.45, ew * 0.7)      # MediaPipe draws cartoon eyes too small
            r["blink"].append({"eye": nx(e["c"]), "w": nr(ew), "h": nr(eh), "tilt": round(f["tilt"], 1)})
        r["focus"] = nx((f["eyes"][0]["c"] + f["eyes"][1]["c"]) / 2)
    elif c["kind"] in ("animal", "human") and c["src"] in ("gemini", "heuristic"):
        g = c["g"]; hx1, hy1, hx2, hy2 = g["head_box"]; hc = ((hx1 + hx2) / 2, (hy1 + hy2) / 2)
        neck = g["neck"] or (hc[0], hy2)
        head = dict(c=np.array(hc), r=((hx2 - hx1) / 2 * 1.05, (hy2 - hy1) / 2 * 1.05), neck=np.array(neck))
        r["breathe"].append({"center": nx((cx, cy)), "radius": nr(bw * 0.35), "amount": 0.025, "period": 1.0})
        for e in g["eyes"]:
            s = max(g["eye_size"] * 0.55, 4); r["blink"].append({"eye": nx(e), "w": nr(s), "h": nr(s)})
        if g["tail_base"] and g["tail_tip"]:
            d = math.dist(g["tail_base"], g["tail_tip"])
            r["rotate"].append({"pivot": nx(g["tail_base"]), "region": nx(g["tail_tip"]), "radius": nr(d * 1.1), "degrees": 24, "period": 0.38})
        r["focus"] = nx(hc)
    else:                                    # body-only: breathing and a gentle sway, nothing that can bend a face
        r["breathe"].append({"center": nx((cx, cy)), "radius": nr(bw * 0.45), "amount": 0.02, "period": 1.4})
        r["focus"] = nx((cx, ys.min() + 0.3 * (ys.max() - ys.min())))
    if head is not None:
        r["rotate"].append({"pivot": nx(head["neck"]), "region": nx(head["c"]), "ellipse": [nr(head["r"][0]), nr(head["r"][1])],
                            "soft": 0.16, "degrees": 2.5 if c["kind"] == "human" else 8, "period": float(rng.uniform(2.4, 3.6)),
                            "hold": 6 * look if c["kind"] == "human" else 0, "hold_env": look != 0})
        r["head"] = [*nx(head["c"]), nr(head["r"][0]), nr(head["r"][1])]
        for b in r["blink"]: b.update(every=float(rng.uniform(2.6, 3.4)), offset=float(rng.uniform(0.5, 2.0)))
        if r["blink"]: off = r["blink"][0]["offset"]; ev = r["blink"][0]["every"]; [b.update(offset=off, every=ev) for b in r["blink"]]
    r["hop"] = c["kind"] == "animal"
    return r
def overlay(img, chars, rigs):
    o = img.copy(); H, W = img.shape[:2]
    col = {"mediapipe": (0, 200, 0), "gemini": (255, 140, 0), "heuristic": (200, 0, 255), "shape": (0, 200, 255)}
    for c, r in zip(chars, rigs):
        cs, _ = cv2.findContours((c["mask"] > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(o, cs, -1, col[c["src"]], 3)
        P = lambda p: (int(p[0] * W), int(p[1] * H))
        if "head" in r:
            hx, hy, rx, ry = r["head"]; cv2.ellipse(o, P((hx, hy)), (int(rx * W), int(ry * W)), 0, 0, 360, (255, 255, 0), 3)
            nk = [q for q in r["rotate"] if "ellipse" in q][0]["pivot"]; cv2.circle(o, P(nk), 10, (255, 0, 0), -1)
            cv2.putText(o, "neck", (P(nk)[0] + 12, P(nk)[1] + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 0), 2)
        for b in r["blink"]:
            cv2.ellipse(o, P(b["eye"]), (int(b["w"] * W), int(b["h"] * W)), b.get("tilt", 0), 0, 360, (0, 0, 255), 2)
        for b in r["breathe"]: cv2.drawMarker(o, P(b["center"]), (255, 0, 255), cv2.MARKER_TILTED_CROSS, 24, 3)
        x1, y1 = r["box"][:2]
        cv2.putText(o, f'{r["kind"]} ({r["src"]})', (x1, max(30, y1 - 10)), cv2.FONT_HERSHEY_SIMPLEX, 1.0, col[c["src"]], 3)
    return o
