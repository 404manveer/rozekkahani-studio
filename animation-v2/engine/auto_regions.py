"""Automatic region masks from rough boxes (SAM, Apache-2.0, via rembg).
Boxes come from a vision model (Gemini) or a file; SAM trims each box to real pixels.
Encode the picture ONCE, then prompt for every box (memory: encoder peaks ~4 GB)."""
import numpy as np, cv2
from PIL import Image

def sam_masks(pic_path, boxes, exclude=None, pad=6):
    """boxes: {name: (x0,y0,x1,y1)} in picture pixels -> {name: bool mask}."""
    from rembg import new_session
    s = new_session("sam")
    pil = Image.open(pic_path).convert("RGB")
    prep = s.prepare_image(pil)
    W, H = pil.size
    out = {}
    for k, (x0, y0, x1, y1) in boxes.items():
        b = [max(0, x0 - pad), max(0, y0 - pad), min(W - 1, x1 + pad), min(H - 1, y1 + pad)]
        ms = prep.predict(sam_prompt=[{"type": "rectangle", "data": b}])
        m = np.array(ms[0].convert("L")) > 128          # first mask returned
        if exclude is not None:
            m &= ~exclude
        out[k] = m
    return out


def guess_window_box(im, exclude=None):
    """Fallback when no vision model gave a window box: biggest very bright, low-saturation blob touching a picture edge."""
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); H, W = im.shape[:2]
    b = ((hsv[..., 1] < 60) & (hsv[..., 2] > 190)).astype(np.uint8)
    if exclude is not None: b[exclude] = 0
    b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    n, l, st, _ = cv2.connectedComponentsWithStats(b)
    best = None
    for i in range(1, n):
        x, y, w, h, a = st[i]
        edge = x <= 2 or y <= 2 or x + w >= W - 2
        if a > 0.004 * H * W and edge and (best is None or a > st[best][4]): best = i
    if best is None: return None
    x, y, w, h, _ = st[best]; return (int(x), int(y), int(x + w), int(y + h))


def _poly(mask, eps=1.5):
    cnts, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cnts, key=cv2.contourArea)
    return [[int(p[0][0]), int(p[0][1])] for p in cv2.approxPolyDP(c, eps, True)]


def build_regions(pic_path, char_mask, cloth_boxes, window_box=None, out_json="regions.json", debug_prefix=None, char_boxes=None, char_mask_out=None):
    """-> regions dict (also written to out_json) that engine/regions.py loads through env REGIONS_JSON.
    cloth_boxes {name:(x0,y0,x1,y1)}; window_box (x0,y0,x1,y1) or None (then guessed)."""
    import json
    im = cv2.imread(pic_path); H, W = im.shape[:2]
    if window_box is None: window_box = guess_window_box(im, char_mask)
    boxes = dict(cloth_boxes)
    if window_box is not None: boxes["__window__"] = window_box
    for i, b in enumerate(char_boxes or []): boxes[f"__char{i}__"] = b          # every character (girl AND puppy), not just the biggest one
    ms = sam_masks(pic_path, boxes, exclude=char_mask if not char_boxes else None)
    if char_boxes:                                                              # union of the SAM character masks + the old mask -> new character mask file
        cm = char_mask.copy()
        for i in range(len(char_boxes)): cm |= ms[f"__char{i}__"]
        cm = cv2.morphologyEx(cm.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) > 0
        if char_mask_out: cv2.imwrite(char_mask_out, cm.astype(np.uint8) * 255)
        for k in list(ms):
            if k in cloth_boxes or k == "__window__": ms[k] = ms[k] & ~cm
    cloths = {}
    for i, (k, (x0, y0, x1, y1)) in enumerate(cloth_boxes.items()):
        m = ms[k]
        if m.sum() < 150: continue                                 # SAM found nothing usable: skip (reported by the QA gate)
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        p = _poly(m); ys = [q[1] for q in p]; hgt = max(ys) - min(ys)
        cloths[k] = dict(poly=p, top=int(min(ys)), amp=float(np.clip(hgt * 0.055 + 1.0, 4.0, 10.0)), phase=round(1.7 * i % 6.28, 2))
    reg = dict(source="automatic: boxes + SAM", cloths=cloths, cloth_z=0.10, char_cut=None, depth_planes=[])
    if window_box is not None and ms["__window__"].sum() > 200:
        wm = ms["__window__"].astype(np.uint8); hull = cv2.convexHull(np.argwhere(wm)[:, ::-1].astype(np.int32))
        reg["window"] = [[int(p[0][0]), int(p[0][1])] for p in hull]
        x0, y0, x1, y1 = window_box; reg["glass_boxes"] = [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        # light enters from the picture edge nearest the window and travels toward the picture centre
        dx, dy = W / 2 - cx, H / 2 - cy; n = (dx * dx + dy * dy) ** 0.5 or 1.0
        reg["sun_dir"] = [round(dx / n, 3), round(dy / n, 3)]
        reg["sun_xy"] = [float(np.clip(cx - reg["sun_dir"][0] * 40, -60, W + 60)), float(np.clip(cy - reg["sun_dir"][1] * 40, -60, H + 60))]
        pad = 15; reg["shaft_src"] = [[max(0, x0 - pad), max(0, y0 - pad)], [min(W, x1 + pad), max(0, y0 - pad)], [min(W, x1 + pad), min(H, y1 + pad)], [max(0, x0 - pad), min(H, y1 + pad)]]
    else:
        reg.update(window=[[0, 0], [1, 0], [1, 1]], glass_boxes=[], shaft_src=[[0, 0], [1, 0], [1, 1]], sun_xy=[W + 40.0, H / 2], sun_dir=[-1.0, 0.0], no_window=True)
    json.dump(reg, open(out_json, "w"), indent=1)
    if debug_prefix:
        vis = im.copy()
        for k, m in ms.items():
            cnts, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            cv2.drawContours(vis, cnts, -1, (0, 255, 255) if k == "__window__" else (0, 0, 255), 2)
            x, y = boxes[k][:2]; cv2.putText(vis, k.strip("_"), (x, max(12, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        cv2.imwrite(debug_prefix + "_regions.png", vis)
    return reg
