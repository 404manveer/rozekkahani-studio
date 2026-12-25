"""Cut the picture into layers for the Blender light pass.
usage: python3 export_assets.py <picture.png> <mask.png> <outdir>
writes: plate.png (wall with characters/cloths painted out), character.png (RGBA), cloth_<name>.png (RGBA, full size) and layers.json"""
import sys, os, json, cv2, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
from regions import CLOTHS
from matte import refine_matte
pic, maskp, outd = sys.argv[1:4]; os.makedirs(outd, exist_ok=True)
im = cv2.imread(pic); H, W = im.shape[:2]
m = (cv2.imread(maskp, 0) > 128).astype(np.uint8)
n, lab, st, _ = cv2.connectedComponentsWithStats(m); k = 1 + np.argmax(st[1:, cv2.CC_STAT_AREA]); m = (lab == k).astype(np.uint8)
m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21))); m[1060:, :128] = 0
M, CH = refine_matte(im, m)
allm = np.zeros((H, W), np.uint8); cms = {}
for name, c in CLOTHS.items():
    cm = np.zeros((H, W), np.uint8); cv2.fillPoly(cm, [np.array(c["poly"], np.int32)], 255); cms[name] = cm; allm |= cm
plate = cv2.inpaint(im, cv2.dilate(allm | (m * 255).astype(np.uint8), np.ones((9, 9), np.uint8)), 6, cv2.INPAINT_TELEA)
cv2.imwrite(os.path.join(outd, "plate.png"), plate)
cv2.imwrite(os.path.join(outd, "character.png"), np.dstack([CH.astype(np.uint8), (M * 255).astype(np.uint8)]))
meta = {"W": W, "H": H, "cloths": {}}
for name, c in CLOTHS.items():
    dif = cv2.GaussianBlur(np.abs(im.astype(np.float32) - plate.astype(np.float32)).max(2), (0, 0), 1.0)
    real = ((dif > 14) & (cms[name] > 0)).astype(np.uint8)
    real = cv2.morphologyEx(real, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    cnts, _ = cv2.findContours(real, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); r2 = np.zeros_like(real)
    if cnts: cv2.drawContours(r2, [max(cnts, key=cv2.contourArea)], -1, 1, -1)
    a = cv2.GaussianBlur(r2.astype(np.float32), (0, 0), 0.8)
    cv2.imwrite(os.path.join(outd, f"cloth_{name}.png"), np.dstack([im, (a * 255).astype(np.uint8)]))
    ys, xs = np.where(r2 > 0); meta["cloths"][name] = dict(top=c["top"], amp=c["amp"], phase=c["phase"], bbox=[int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())])
json.dump(meta, open(os.path.join(outd, "layers.json"), "w"), indent=1); print("exported", list(meta["cloths"]))

# depth proxy (no character): how far each part of the wall comes toward the camera, 0..1  (hand-made for this picture; replace by a real depth map later)
def poly_f(pts):
    t_ = np.zeros((H, W), np.float32); cv2.fillPoly(t_, [np.array(pts, np.int32)], 1.0); return t_
gy = np.mgrid[0:H, 0:W][0].astype(np.float32); Z = np.zeros((H, W), np.float32)
for pts, z_ in [([(573, 0), (720, 0), (720, 400), (573, 400)], 0.18), ([(0, 0), (140, 0), (140, 460), (0, 460)], 0.22), ([(0, 640), (215, 640), (215, 1000), (0, 1000)], 0.30),
                ([(530, 520), (720, 500), (720, 940), (530, 940)], 0.30), ([(653, 853), (720, 853), (720, 1280), (653, 1280)], 0.50), ([(0, 980), (98, 1010), (112, 1280), (0, 1280)], 0.55), ([(640, 987), (720, 987), (720, 1280), (640, 1280)], 0.55)]:
    Z = np.maximum(Z, poly_f(pts) * z_)
Z = np.maximum(Z, np.clip((gy - 1040) / 240, 0, 1) * 0.40); Z = cv2.GaussianBlur(Z, (0, 0), 5)
cv2.imwrite(os.path.join(outd, "depth.png"), (np.clip(Z, 0, 1) * 65535).astype(np.uint16)); print("depth exported")
