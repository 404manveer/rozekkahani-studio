"""Animation V2, step 1 (experiment): environment-only motion on ONE picture. Nothing here touches production.
Effects: wind on hanging cloth (travelling wave, gusts), window light beams that breathe, dust motes only inside the beams,
a slowly moving cast shadow of the character on the wall (light direction drifts), a drifting cloud-shadow over the room,
warm rim light on the window side of the character, slow parallax between background and character, gentle breathing.
Usage: python3 render_step1.py <picture.png> <mask.png> <out.mp4> [seconds]"""
import sys, math, subprocess, json
import cv2, numpy as np
from regions import CLOTHS, WINDOW, GLASS_BOXES, SHAFT_SRC, SUN_XY, SUN_DIR, CHAR_CUT, DEPTH_PLANES, DEPTH_AUTO_CLOTH_Z
from matte import refine_matte
pic, maskp, out = sys.argv[1:4]; SEC = float(sys.argv[4]) if len(sys.argv) > 4 else 8.0
import os
NOFX = os.environ.get('NOFX') == '1'
FPS = 30; N = int(SEC * FPS)
im = cv2.imread(pic); H, W = im.shape[:2]
rng = np.random.RandomState(7)

# ---- character mask (cleaned): biggest piece, no thin spills, feathered
m = cv2.imread(maskp, 0); m = (m > 128).astype(np.uint8)
n, lab, st, _ = cv2.connectedComponentsWithStats(m); keep = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= 0.2 * st[1:, cv2.CC_STAT_AREA].max()]; m = np.isin(lab, keep).astype(np.uint8)       # all characters (girl AND puppy), not only the biggest
m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21)))
if CHAR_CUT: m[CHAR_CUT[0]:, :CHAR_CUT[1]] = 0           # floor/stack spill (picture specific)
M, CHRGB = refine_matte(im, m)                         # soft alpha that follows the picture's own edge + edge colour cleaned (no wall-coloured fringe)

# ---- cloth layers cut out of the plate; plate gets the wall filled in behind them
cloth_masks = {}
allm = np.zeros((H, W), np.uint8)
for name, c in CLOTHS.items():
    cm = np.zeros((H, W), np.uint8); cv2.fillPoly(cm, [np.array(c["poly"], np.int32)], 255); cloth_masks[name] = cm; allm |= cm
plate = cv2.inpaint(im, cv2.dilate(allm | (m * 255).astype(np.uint8), np.ones((9, 9), np.uint8)), 6, cv2.INPAINT_TELEA)
plate = cv2.GaussianBlur(plate, (0, 0), 0.6)
# the wall behind the character is only seen during parallax; blur the filled part so it reads as soft, not as a ghost
fillzone = cv2.GaussianBlur(cv2.dilate((m * 255).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32) / 255, (0, 0), 3)[..., None]
plate = (plate * fillzone + cv2.GaussianBlur(plate, (0, 0), 7) * 0 + plate * (1 - fillzone)).astype(np.uint8)

def fbm(h, w, scales=(0.9, 2.2), wts=(0.6, 0.4), seed=3):
    r = np.random.RandomState(seed); o = np.zeros((h, w), np.float32)
    for sc, wt in zip(scales, wts):
        n = cv2.GaussianBlur(r.randn(h, w).astype(np.float32), (0, 0), sc); o += wt * n / (n.std() + 1e-6)
    return o / (o.std() + 1e-6)
grain = fbm(H, W)                                            # plaster / paper grain
plate_clean = plate.copy()
plate = np.clip(plate.astype(np.float32) * (1 + 0.006 * grain[..., None]), 0, 255).astype(np.uint8)       # fine plaster grain (kept subtle)
gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
def sstep(a): a = np.clip(a, 0, 1); return a * a * (3 - 2 * a)

cloth_layers = {}
for name, c in CLOTHS.items():
    ys, xs = np.where(cloth_masks[name] > 0); pad = 60
    x1, y1, x2, y2 = max(0, xs.min() - pad), max(0, ys.min() - pad), min(W, xs.max() + pad), min(H, ys.max() + pad)
    # keep only the pixels that really differ from the wall painted in behind (the outline I marked by hand also holds bare wall)
    dif = cv2.GaussianBlur(np.abs(im.astype(np.float32) - plate_clean.astype(np.float32)).max(2), (0, 0), 1.0)
    real = ((dif > 14) & (cloth_masks[name] > 0)).astype(np.uint8)
    real = cv2.morphologyEx(real, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    cnts, _ = cv2.findContours(real, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    real2 = np.zeros_like(real)
    if cnts: cv2.drawContours(real2, [max(cnts, key=cv2.contourArea)], -1, 1, -1)             # biggest piece, holes filled
    print(name, "outline px", int((cloth_masks[name] > 0).sum()), "-> real cloth px", int(real2.sum()), flush=True)
    a_full, rgb_full = refine_matte(im, real2 if real2.sum() > 200 else (cloth_masks[name] > 0).astype(np.uint8), band=3, tighten=0.5)
    rgb = im[y1:y2, x1:x2].astype(np.float32).copy(); a = cv2.GaussianBlur(cv2.dilate(real2 if real2.sum() > 200 else (cloth_masks[name] > 0).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 0.8)[y1:y2, x1:x2].copy()      # original pixels keep their ink outline
    hh_, ww_ = a.shape; lyy, lxx = np.mgrid[0:hh_, 0:ww_].astype(np.float32)
    weave = 1 + 0.018 * np.sin(lxx * 2.3 + 0.4 * np.sin(lyy * 0.21)) * np.sin(lyy * 2.3 + 0.4 * np.sin(lxx * 0.19)) + 0.0 * fbm(hh_, ww_, (0.8, 2.5), (0.6, 0.4), seed=11 + len(cloth_layers))
    rgb = np.clip(rgb * weave[..., None], 0, 255)                                 # woven fabric texture, attached to the cloth so it travels with the wind
    cloth_layers[name] = dict(box=(x1, y1, x2, y2), rgb=rgb, a=a, **c)

# ---- light: beams from the window
def beam_mask(t):
    """soft diagonal bands leaving the window toward lower-left; angle and strength drift slowly."""
    ang = math.radians(-8 + 2.2 * math.sin(2 * math.pi * t / 11.0))     # light direction wanders a little
    inten = 0.78 + 0.16 * math.sin(2 * math.pi * t / 6.3 + 0.8) + 0.06 * math.sin(2 * math.pi * t / 2.7)
    b = np.zeros((H, W), np.float32)
    for (x0, y0, width, length, wgt) in [(690, 360, 38, 1100, 1.0), (700, 470, 26, 950, 0.75), (680, 420, 14, 800, 0.55)]:
        dx, dy = -math.sin(math.radians(52) + ang), math.cos(math.radians(52) + ang)     # direction (left, down)
        nx, ny = -dy, dx
        p = [(x0 + nx * width / 2, y0 + ny * width / 2), (x0 - nx * width / 2, y0 - ny * width / 2),
             (x0 - nx * width * 2.2 + dx * length, y0 - ny * width * 2.2 + dy * length), (x0 + nx * width * 2.2 + dx * length, y0 + ny * width * 2.2 + dy * length)]
        tmp = np.zeros((H, W), np.float32); cv2.fillPoly(tmp, [np.array(p, np.int32)], wgt)
        b += tmp
    b = cv2.GaussianBlur(b, (0, 0), 26)
    along = np.clip(1 - np.sqrt(((gx - 700) / 650) ** 2 + ((gy - 380) / 1000) ** 2), 0, 1)      # fades with distance from window
    return np.clip(b * along * inten, 0, 1), inten
win_mask = np.zeros((H, W), np.float32); cv2.fillPoly(win_mask, [np.array(WINDOW, np.int32)], 1.0); win_mask = cv2.GaussianBlur(win_mask, (0, 0), 6)

# ---- dust motes: born and drifting inside the beams
NM = 90
mx = rng.uniform(250, 720, NM); my = rng.uniform(300, 1100, NM); mvx = rng.uniform(-3, 2, NM); mvy = rng.uniform(-6, 4, NM)
mr = rng.uniform(1.8, 4.2, NM); mph = rng.uniform(0, 6.28, NM); msp = rng.uniform(0.6, 1.8, NM)

# ---- rim light direction (faces the window = right)
dMdx = cv2.Sobel(M, cv2.CV_32F, 1, 0, ksize=3)
rim = np.clip(-dMdx * 1.2, 0, 1) * cv2.GaussianBlur(np.clip(M - cv2.erode(M, np.ones((15, 15), np.uint8)), 0, 1), (0, 0), 2.0)
rim[1000:, :] = 0; rim = cv2.GaussianBlur(rim, (0, 0), 1.5)

# ---- character shadow on the wall (light from the right -> shadow falls left and down)
def shadow_img(t):
    off = -72 + 14 * math.sin(2 * math.pi * t / 9.0 + 0.4)
    far = cv2.GaussianBlur(cv2.warpAffine(M, np.float32([[1, -0.06, off], [0, 1.0, 26]]), (W, H), flags=cv2.INTER_LINEAR), (0, 0), 20)       # soft, far from the body
    near = cv2.GaussianBlur(cv2.warpAffine(M, np.float32([[1, -0.03, off * 0.35], [0, 1.0, 10]]), (W, H), flags=cv2.INTER_LINEAR), (0, 0), 6)  # sharp right beside the body
    return np.clip(0.62 * far + 0.55 * near * (1 - M), 0, 1)
AO = np.clip(cv2.GaussianBlur(M, (0, 0), 24) * 1.15 - M * 0.9, 0, 1)                                  # contact darkening in the gap around the figure (ambient occlusion)
AO[1050:, :] *= 0.5
# ---- v3 additions -----------------------------------------------------------------------------------------
# leaf-shadow texture (light through trees outside the window): soft blobs, wraps when shifted
lt = np.zeros((H + 300, W + 300), np.float32)
for _ in range(150):
    cv2.ellipse(lt, (int(rng.uniform(0, W + 300)), int(rng.uniform(0, H + 300))), (int(rng.uniform(16, 46)), int(rng.uniform(10, 30))), rng.uniform(0, 180), 0, 360, 1.0, -1)
lt = cv2.GaussianBlur(lt, (0, 0), 13); lt = (lt - lt.min()) / (lt.max() - lt.min() + 1e-6)
def dapple(t):
    ox = 70 + 34 * math.sin(2 * math.pi * t / 4.7) + 14 * math.sin(2 * math.pi * t / 1.7); oy = 70 + 16 * math.sin(2 * math.pi * t / 3.3 + 1.0)
    A = np.float32([[1, 0, -ox], [0, 1, -oy]])
    return cv2.warpAffine(lt, A, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
# fabric mask for the shimmer: saturated greens / blues / pinks / yellows; no wood or skin (orange-brown hues), not the character
hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); hh, ss, vv = hsv[..., 0].astype(np.int32), hsv[..., 1].astype(np.float32) / 255, hsv[..., 2].astype(np.float32) / 255
fab = (((hh >= 28) & (hh <= 135)) | (hh >= 140) | (hh <= 4)) & (ss > 0.28) & (vv > 0.35)
fab = cv2.morphologyEx(fab.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(np.float32)
fab = cv2.GaussianBlur(fab, (0, 0), 1.2) * (1 - cv2.GaussianBlur(cv2.dilate((m * 255).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32) / 255, (0, 0), 2))
# projected window panes on the back wall (a skewed 2x3 grid whose light patch drifts as the sun moves)
def pane_light(t):
    dxo = -22 * math.sin(2 * math.pi * t / 13.0); dyo = 18 * math.sin(2 * math.pi * t / 17.0 + 1.2)
    ox, oy, pw, ph, gap, skx = 255 + dxo, 70 + dyo, 112, 92, 16, 0.28
    pm = np.zeros((H, W), np.float32)
    for r_ in range(3):
        for c_ in range(2):
            x0 = ox + c_ * (pw + gap); y0 = oy + r_ * (ph + gap)
            q = [(x0 + skx * 0, y0), (x0 + pw, y0), (x0 + pw + skx * ph, y0 + ph), (x0 + skx * ph, y0 + ph)]
            cv2.fillPoly(pm, [np.array(q, np.int32)], 1.0)
    return cv2.GaussianBlur(pm, (0, 0), 7)
NF = 75
fx_ = rng.uniform(0, W, NF); fy_ = rng.uniform(150, 1200, NF); fvx = rng.uniform(1, 7, NF); fvy = rng.uniform(-11, -3, NF); fr_ = rng.uniform(1.0, 2.2, NF); fph = rng.uniform(0, 6.28, NF)
NB = 9
bkx = rng.uniform(420, 700, NB); bky = rng.uniform(420, 900, NB); bkr = rng.uniform(5, 10, NB); bkph = rng.uniform(0, 6.28, NB)

# ================= v5: depth proxy, GTAO-style AO, flow map, emissive+bloom, volumetric shafts, particles, floor reflection ==========
def poly_f(pts, blur=0.0):
    t_ = np.zeros((H, W), np.float32); cv2.fillPoly(t_, [np.array(pts, np.int32)], 1.0)
    return cv2.GaussianBlur(t_, (0, 0), blur) if blur else t_
# Hand-built depth proxy for THIS picture (Z = how far toward the camera, 0 = back wall). A trained depth model could not be downloaded here,
# so these are approximate planes: shelves, counters, floor ramp, foreground stacks, the character.
Z = np.zeros((H, W), np.float32)
for pts, z_ in DEPTH_PLANES:
    Z = np.maximum(Z, poly_f(pts) * z_)
if DEPTH_AUTO_CLOTH_Z:
    for _n, _c in cloth_masks.items(): Z = np.maximum(Z, (_c > 0).astype(np.float32) * DEPTH_AUTO_CLOTH_Z)
Z = np.maximum(Z, np.clip((gy - 0.8125 * H) / (0.1875 * H), 0, 1) * 0.40)                  # floor comes toward the camera
Z = np.maximum(Z, M * 0.45)                                                     # character + stool
Z = cv2.GaussianBlur(Z, (0, 0), 5)
def gtao(Zm, scale=4, radius=30, dirs=10, steps=8, relief=16.0):
    """Ground-truth-style ambient occlusion: for each pixel, search outward along several directions for the highest horizon angle
    in the height field, visibility = 1 - sin(horizon), averaged over directions. Done at quarter resolution."""
    z = cv2.resize(Zm, (W // scale, H // scale), interpolation=cv2.INTER_AREA) * relief
    h_, w_ = z.shape; vis = np.zeros_like(z); r_ = radius / scale
    for d in range(dirs):
        a_ = 2 * math.pi * (d + 0.37) / dirs; dx_, dy_ = math.cos(a_), math.sin(a_); hor = np.zeros_like(z)
        for k_ in range(1, steps + 1):
            dist = r_ * k_ / steps
            zs = cv2.warpAffine(z, np.float32([[1, 0, -dx_ * dist], [0, 1, -dy_ * dist]]), (w_, h_), borderMode=cv2.BORDER_REPLICATE)
            hor = np.maximum(hor, (zs - z) / dist * (1.0 - 0.6 * (k_ / steps) ** 2))
        vis += 1 - hor / np.sqrt(1 + hor * hor)
    ao_ = 1 - vis / dirs
    return cv2.GaussianBlur(cv2.resize(ao_, (W, H), interpolation=cv2.INTER_CUBIC), (0, 0), 3)
GTAO = np.clip(gtao(Z) * 1.0, 0, 1)
plate = np.clip(plate.astype(np.float32) * (1 - 0.24 * GTAO[..., None]), 0, 255).astype(np.uint8)          # baked into the textured plate only

# flow map: divergence-free curl-noise field, animated by two-phase cycling (no stretching)
def make_flow(h_, w_, seed=5):
    p_ = cv2.GaussianBlur(np.random.RandomState(seed).randn(h_, w_).astype(np.float32), (0, 0), 7); p_ /= p_.std()
    fx_, fy_ = np.gradient(p_, axis=0), -np.gradient(p_, axis=1); n_ = np.sqrt(fx_ ** 2 + fy_ ** 2).mean() + 1e-6
    return fx_ / n_, fy_ / n_
FL_X, FL_Y = make_flow(H // 4, W // 4)
def flow_at(xs, ys):
    xi = np.clip((xs / 4).astype(int), 0, W // 4 - 1); yi = np.clip((ys / 4).astype(int), 0, H // 4 - 1); return FL_X[yi, xi], FL_Y[yi, xi]
def flow_distort(img, x1, y1, x2, y2, t, amp, speed=0.10):
    """Distort img[y1:y2, x1:x2] by the flow map, blending two phases offset by half a cycle."""
    h_, w_ = y2 - y1, x2 - x1; fxr = cv2.resize(FL_X, (W, H))[y1:y2, x1:x2]; fyr = cv2.resize(FL_Y, (W, H))[y1:y2, x1:x2]
    gxr, gyr = np.meshgrid(np.arange(x1, x2, dtype=np.float32), np.arange(y1, y2, dtype=np.float32)); out = 0
    for ph in (0.0, 0.5):
        f_ = (t * speed + ph) % 1.0; wgt = 1 - abs(2 * f_ - 1)
        out = out + wgt * cv2.remap(img, (gxr - x1 + fxr * amp * (f_ - 0.5) * 2).astype(np.float32), (gyr - y1 + fyr * amp * (f_ - 0.5) * 2).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return out

# emissive map: the bright window glass (plate space)
hsv0 = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
glass = ((hsv0[..., 1] < 22) & (hsv0[..., 2] > 178)).astype(np.float32)                          # pale, almost white panes
glass *= np.clip(sum(poly_f(b_) for b_ in GLASS_BOXES), 0, 1)
EMIT = cv2.GaussianBlur(glass, (0, 0), 1.5) * (1 - M)
EM_SCALE = float(os.environ.get('EM_SCALE', 1.0)); print('glass area px', int(glass.sum()), flush=True)
def bloom_of(em):
    q = cv2.resize(em, (W // 4, H // 4), interpolation=cv2.INTER_AREA); o = 0
    for sg, wt in ((2, 0.55), (6, 0.35), (16, 0.30)): o = o + wt * cv2.GaussianBlur(q, (0, 0), sg)
    return cv2.GaussianBlur(cv2.resize(o, (W, H), interpolation=cv2.INTER_CUBIC), (0, 0), 1.0)

# volumetric light shafts (half resolution, radial accumulation away from the window, blocked by the character and cloths)
HW, HH = W // 2, H // 2; SXY = (SUN_XY[0] / 2, SUN_XY[1] / 2)
Mh = cv2.resize(M, (HW, HH)); clothu = np.zeros((H, W), np.float32)
for _n, _c in cloth_masks.items(): clothu = np.maximum(clothu, _c.astype(np.float32) / 255)
Occ = 1 - np.clip(Mh + 0.55 * cv2.resize(clothu, (HW, HH)), 0, 1)
src0 = cv2.resize(cv2.GaussianBlur(poly_f(SHAFT_SRC), (0, 0), 10), (HW, HH))
hx, hy = np.meshgrid(np.arange(HW, dtype=np.float32), np.arange(HH, dtype=np.float32))
ang_h = np.arctan2(hy - SXY[1], hx - SXY[0]); dist_h = np.sqrt((hx - SXY[0]) ** 2 + (hy - SXY[1]) ** 2)
dirw = 0.15 + 0.85 * np.clip(np.cos(ang_h - math.atan2(SUN_DIR[1], SUN_DIR[0])), 0, 1) ** 1.4             # sun comes down toward lower-left
atten = np.exp(-dist_h / 330.0)
def shafts(t):
    T = src0 * 0.9 * Occ
    acc = np.zeros_like(T); K = 44; dec = 1.0; q = 1.0
    for k in range(K):
        A_ = np.float32([[1 / q, 0, SXY[0] * (1 - 1 / q)], [0, 1 / q, SXY[1] * (1 - 1 / q)]])
        acc += dec * cv2.warpAffine(T, A_, (HW, HH), borderMode=cv2.BORDER_CONSTANT); dec *= 0.955; q *= 0.935       # geometric steps reach far into the room
    acc *= 0.050
    streak = 0.62 + 0.38 * np.sin(ang_h * 17 + 0.06 * t) * np.sin(ang_h * 7 - 0.04 * t + 1.0)       # rays waver slowly over time
    sh_ = np.clip(acc * dirw * streak * 1.0, 0, 1)
    return cv2.GaussianBlur(cv2.resize(sh_, (W, H), interpolation=cv2.INTER_LINEAR), (0, 0), 2.0)

# floor reflection: glossy tiles mirror the figure + stool about their own contact line (a thin strip: the picture is cropped at the feet)
colbot = np.zeros(W, np.int32); mm = (M > 0.5)
for x_ in range(W):
    yz = np.where(mm[1100:1279, x_])[0]; colbot[x_] = (1100 + yz.max()) if len(yz) else 0
REFL = dict(colbot=colbot)

# unified particle system: dust (lit by shafts), sparkles (emissive -> bloom), fibres; all advected by the flow map
NP = 150; rngp = np.random.RandomState(21)
P = dict(x=np.zeros(NP, np.float32), y=np.zeros(NP, np.float32), vx=np.zeros(NP, np.float32), vy=np.zeros(NP, np.float32),
         age=np.zeros(NP, np.float32), life=np.ones(NP, np.float32), r=np.ones(NP, np.float32), kind=np.zeros(NP, np.int32), tw=np.zeros(NP, np.float32))
def spawn(i, initial=False):
    kd = rngp.choice(3, p=[0.55, 0.15, 0.30]); P["kind"][i] = kd; P["tw"][i] = rngp.uniform(0, 6.28)
    if kd == 0:   P["x"][i], P["y"][i], P["r"][i], P["life"][i] = rngp.uniform(230, 715), rngp.uniform(330, 1100), rngp.uniform(1.8, 3.8), rngp.uniform(6, 12)
    elif kd == 1: P["x"][i], P["y"][i], P["r"][i], P["life"][i] = rngp.uniform(520, 712), rngp.uniform(300, 760), rngp.uniform(2.2, 4.0), rngp.uniform(3, 7)
    else:         P["x"][i], P["y"][i], P["r"][i], P["life"][i] = rngp.uniform(0, 700), rngp.uniform(500, 1250), rngp.uniform(1.0, 1.8), rngp.uniform(8, 16)
    P["vx"][i], P["vy"][i] = 0.0, 0.0; P["age"][i] = rngp.uniform(0, P["life"][i]) if initial else 0.0
for i_ in range(NP): spawn(i_, True)
def step_particles(t, dt):
    fxp, fyp = flow_at(P["x"], P["y"])
    ax = fxp * 26 + 3.0 * np.sin(t * 0.7 + P["tw"]); ay = fyp * 26 - np.where(P["kind"] == 1, 5.0, 2.0)           # gentle updraft
    P["vx"] = P["vx"] * 0.93 + ax * dt; P["vy"] = P["vy"] * 0.93 + ay * dt; P["x"] += P["vx"] * 60 * dt * 0.35; P["y"] += P["vy"] * 60 * dt * 0.35; P["age"] += dt
    dead = (P["age"] > P["life"]) | (P["x"] < -10) | (P["x"] > W + 10) | (P["y"] < 120) | (P["y"] > H + 10)
    for i_ in np.where(dead)[0]: spawn(i_)
SPR = {}
def sprite(r_):
    r_ = int(round(r_ * 2)) / 2
    if r_ not in SPR:
        k_ = int(r_ * 6) | 1; g_ = cv2.getGaussianKernel(k_, r_ * 0.85); sp_ = (g_ @ g_.T).astype(np.float32); SPR[r_] = sp_ / sp_.max()
    return SPR[r_]
def stamp(buf, x_, y_, r_, val):
    sp_ = sprite(r_); h_, w_ = sp_.shape; x0, y0 = int(x_) - w_ // 2, int(y_) - h_ // 2
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w_), min(H, y0 + h_)
    if xb > xa and yb > ya: buf[ya:yb, xa:xb] += sp_[ya - y0:yb - y0, xa - x0:xb - x0] * val

# ---- optional Blender light passes (see ../blender/light_pass.py): real soft shadows, sun patches through the window, fog shafts
BL_DIR = os.environ.get("BL_DIR"); BL_FPS = float(os.environ.get("BL_FPS", 10)); BLK = float(os.environ.get("BL_K", 0.45)); BLV = float(os.environ.get("BL_V", 0.55))
BL_N = len([f for f in os.listdir(BL_DIR) if f.startswith("surf_")]) if BL_DIR else 0
BL_KEYS = json.load(open(os.path.join(BL_DIR, "keys.json"))) if BL_DIR and os.path.exists(os.path.join(BL_DIR, "keys.json")) else None   # few key frames per shot, looped
_blc = {}
def bl_pass(kind, i):
    key = (kind, i)
    if key not in _blc:
        g = cv2.imread(os.path.join(BL_DIR, f"{kind}_{i:04d}.png"), 0).astype(np.float32) / 255
        _blc[key] = cv2.GaussianBlur(cv2.resize(g, (W, H), interpolation=cv2.INTER_CUBIC), (0, 0), 1.5 if kind == "surf" else 4.0)
        if len(_blc) > 12: _blc.pop(next(iter(_blc)))
    return _blc[key]
def bl_get(kind, t):
    if BL_KEYS:                                                                                   # cyclic blend between the key frames (smoothstep)
        P = BL_KEYS["period"]; K = len(BL_KEYS["times"]); u = (t % P) / P * K; i0 = int(u) % K; a = u - int(u); a = a * a * (3 - 2 * a)
        return bl_pass(kind, i0) * (1 - a) + bl_pass(kind, (i0 + 1) % K) * a
    f = min(t * BL_FPS, BL_N - 1.001); i0 = int(f); a = f - i0                                  # blend between the two nearest rendered frames
    return bl_pass(kind, i0) * (1 - a) + bl_pass(kind, i0 + 1) * a
if BL_DIR:
    _s0 = bl_pass("surf", 0); BL_REF = float(np.median(_s0[(M < 0.01)])); _v0 = bl_pass("vol", 0); BL_VBASE = float(np.percentile(_v0, 5)); BL_VSPAN = float(np.percentile(_v0, 99.5) - BL_VBASE) + 1e-6
    print("blender passes:", BL_N, "frames, surface reference", round(BL_REF, 3), flush=True)
# the glow of the window follows the light level, and a very large "window" (a whole sky) glows less: it must not brighten the whole picture (27 Dec 2026, shot 13)
WIN_GLOW = min(1.0, EM_SCALE) * min(1.0, 0.14 / max(float(np.mean(win_mask)), 1e-6))
ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                       "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "veryfast", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
cx0, cy0 = W / 2, H * 0.45
stats = dict(frames=N)
AUTO_EXPO = os.environ.get("AUTO_EXPO") == "1"; EXPO_G = None                                  # set by the automatic pipeline; OFF for the approved shop look
if AUTO_EXPO:
    _wd = cv2.GaussianBlur(cv2.dilate(win_mask, np.ones((61, 61), np.uint8)), (0, 0), 25); EXPO_W = np.clip(1 - _wd * 1.6, 0, 1).astype(np.float32)
    EXPO_OUT = cv2.resize(EXPO_W, (W // 8, H // 8)) > 0.9
    EXPO_REF = float(cv2.cvtColor(cv2.resize(im, (W // 8, H // 8), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)[EXPO_OUT].mean())

for i in range(N):
    t = i / FPS; u = i / max(N - 1, 1)
    # camera: background and character drift at different rates (parallax), slow push-in
    sp = 1.0 + 0.016 * sstep(u); sc = 1.0 + 0.034 * sstep(u)
    shift = 5 * math.sin(2 * math.pi * u * 0.5)
    Ap = np.float32([[sp, 0, cx0 - sp * cx0 - shift * 0.4], [0, sp, cy0 - sp * cy0]])
    Ac = np.float32([[sc, 0, cx0 - sc * cx0 + shift * 0.9], [0, sc, cy0 - sc * cy0]])

    # 1) plate + cloth swaying in the wind
    base = (plate_clean if NOFX else plate).astype(np.float32)
    gust = (0.0 if NOFX else 1.0) * (0.62 + 0.30 * math.sin(2 * math.pi * t / 5.2 + 0.4) + 0.14 * math.sin(2 * math.pi * t / 1.9))
    clothA = np.zeros((H, W), np.float32)
    for name, L in cloth_layers.items():
        x1, y1, x2, y2 = L["box"]; h, w = L["a"].shape
        ly = np.arange(h, dtype=np.float32)[:, None] + y1; lx = np.arange(w, dtype=np.float32)[None, :] + x1
        s = np.clip((ly - L["top"]) / max(1.0, (y2 - L["top"] - 30)), 0, 1)                  # 0 at the hanger, 1 at the hem
        wave = np.sin(2 * math.pi * (t / 2.3 - 0.55 * s) + L["phase"]) + 0.35 * np.sin(2 * math.pi * (t / 1.1 - 1.1 * s) + 2 * L["phase"])
        dx = L["amp"] * gust * (s ** 1.35) * wave * np.ones_like(lx)
        dy = -0.35 * np.abs(dx) * s                                                         # hem lifts a little as it swings
        mapx = (lx + dx - x1).astype(np.float32) * np.ones((h, 1), np.float32); mapy = (ly + dy - y1).astype(np.float32) * np.ones((1, w), np.float32)
        rgb = cv2.remap(L["rgb"], mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        a = cv2.remap(L["a"], mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        if not NOFX:
            fold = np.gradient(cv2.GaussianBlur(dx, (0, 0), 3.0), axis=0)                       # where the cloth bends toward / away from the light (window on the right)
            rgb = np.clip(rgb * (1 + np.clip(fold * 1.2, -0.05, 0.05))[..., None], 0, 255)
            # soft cast shadow on the wall: shifted away from the light, blurrier the farther the cloth hangs from its hanger
            Ash = np.float32([[1, 0, -13 - 3 * s.mean()], [0, 1, 7]])
            if BL_DIR: Ash = np.float32([[1, 0, -13 - 3 * s.mean()], [0, 1, 7]])
            sh1 = cv2.GaussianBlur(cv2.warpAffine(a, Ash, (w, h)), (0, 0), 2.5); sh2 = cv2.GaussianBlur(cv2.warpAffine(a, Ash, (w, h)), (0, 0), 7)
            wq = np.clip(s, 0, 1) * np.ones((1, w), np.float32)
            shd = (sh1 * (1 - wq) + sh2 * wq) * (1 - a)                                           # not on the cloth itself
            if not BL_DIR: base[y1:y2, x1:x2] *= (1 - 0.12 * shd)[..., None] * np.array([1, 1, 1], np.float32)
        clothA[y1:y2, x1:x2] = np.maximum(clothA[y1:y2, x1:x2], a)
        a = a[..., None]
        base[y1:y2, x1:x2] = base[y1:y2, x1:x2] * (1 - a) + rgb * a
    # 2) character shadow on the wall (before the character is drawn)
    sh = shadow_img(t)[..., None] * (0.0 if NOFX else 1.0)
    if BL_DIR and not NOFX:
        blS = bl_get("surf", t); blf = np.clip(1 + BLK * (blS / BL_REF - 1), 0.66, 1.18); blf = 1 + (blf - 1) * (1 - 0.8 * np.clip(clothA, 0, 1))      # moving cloth keeps its own look; Blender still shades the wall around it        # Blender: shadows of tailor + cloths, sun patches, relief shading
        base = base * blf[..., None] * np.array([0.97, 0.99, 1.0], np.float32)
    else:
        base = base * (1 - 0.15 * sh * np.array([0.8, 0.9, 1.0], np.float32)) * (1 - (0.0 if NOFX else 0.10) * AO[..., None])
    # 3) light beams on the background
    bm, inten = beam_mask(t)
    if NOFX: bm = bm * 0; inten = 0.0; dap = None
    else:
        if BL_DIR: shf = np.clip((bl_get('vol', t) - BL_VBASE) / BL_VSPAN, 0, 1) ** 1.3 * BLV; bm = np.clip(0.15 * bm + 1.1 * shf, 0, 1)
        else: shf = shafts(t); bm = np.clip(0.35 * bm + 1.25 * shf, 0, 1)                         # steady light: no drifting leaf pattern over static objects
    warm = np.array([150, 215, 255], np.float32)                                              # BGR warm
    lightmask = (1 - 0.80 * np.clip(clothA, 0, 1))                                            # swaying cloth keeps its own shading; it gets only 20% of the extra light
    base = base * (1 + 0.42 * (bm * lightmask)[..., None] * (warm / 255)) + (255 - base) * ((bm * lightmask)[..., None] * 0.07) * (warm / 255)
    if not NOFX:
        if not BL_DIR: pl = pane_light(t); base = base + (255 - base) * ((pl * lightmask)[..., None] * 0.12) * (warm / 255)                    # window panes on the wall (slow drift only)
        # floor reflection of the figure + stool (mirror about each column's lowest point), wobbled by the flow map, fading with distance
        y0r, y1r = 1200, H; cb = REFL["colbot"]; refl = np.zeros((y1r - y0r, W), np.float32)
        yy_, xx_ = np.mgrid[y0r:y1r, 0:W]; srcy = (2 * cb[None, :] - yy_).astype(np.float32); valid = (cb[None, :] > 0) & (yy_ > cb[None, :]) & (srcy > 0)
        srcM = cv2.remap(M, xx_.astype(np.float32), np.clip(srcy, 0, H - 1), cv2.INTER_LINEAR); fade = np.exp(-(yy_ - cb[None, :]) / 14.0)
        refl = srcM * valid * fade
        refl = flow_distort(refl.astype(np.float32), 0, y0r, W, y1r, t, 4.0)
        rgbr = cv2.remap(CHRGB.astype(np.float32), xx_.astype(np.float32), np.clip(srcy, 0, H - 1), cv2.INTER_LINEAR)
        base[y0r:y1r] = base[y0r:y1r] * (1 - 0.30 * refl[..., None]) + rgbr * 0.30 * refl[..., None] * 0.9
    base = base + warm * win_mask[..., None] * ((0.12 + 0.10 * inten) * WIN_GLOW if not NOFX else 0)                          # window glow
    plate_w = cv2.warpAffine(np.clip(base, 0, 255).astype(np.uint8), Ap, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    # 4) character layer: breathing + rim light, then parallax
    k = (0.0 if NOFX else 0.0065) * math.sin(2 * math.pi * t / 3.6)
    bx, by, r = 372.0, 760.0, 300.0
    d = np.clip(1 - np.sqrt((gx - bx) ** 2 + (gy - by) ** 2) / r, 0, 1); f = d * d * (3 - 2 * d)
    mapx = gx - (gx - bx) * k * f * 0.6; mapy = gy - (gy - by) * k * f
    ch = cv2.remap(CHRGB.astype(np.float32), mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    al = cv2.remap(M, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    ch = ch + (255 - ch) * (rim[..., None] * 0.14) * (warm / 255)
    if BL_DIR and not NOFX: ch = ch * np.clip(1 + 0.45 * BLK * (blS / BL_REF - 1), 0.85, 1.12)[..., None]
    ch_w = cv2.warpAffine(ch, Ac, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    al_w = cv2.warpAffine(al, Ac, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)[..., None]
    frame = plate_w.astype(np.float32) * (1 - al_w) + ch_w * al_w

    # 5) cloud shadow drifting over the room (light gets a little dimmer and cooler as it passes)
    pos = (gx * 0.8 + gy * 0.6) - 430
    band = np.exp(-(pos / 360.0) ** 2)
    frame = frame * (1 - (0.0 if NOFX else 0.05 * (0.6 + 0.4 * math.sin(2 * math.pi * t / 9.0))) * band[..., None] * np.array([1.0, 0.97, 0.93], np.float32))

    # 6) particle system (dust / sparkles / fibres), advected by the flow map
    if not NOFX:
        step_particles(t, 1.0 / FPS)
        dustb = np.zeros((H, W), np.float32); emisb = np.zeros((H, W), np.float32)
        for j in range(NP):
            kd = P["kind"][j]; ag = P["age"][j] / P["life"][j]; fade = math.sin(math.pi * min(max(ag, 0), 1)) ** 0.7; tw = 0.6 + 0.4 * math.sin(t * 2.2 + P["tw"][j])
            xi, yi = int(P["x"][j]), int(P["y"][j])
            if not (0 <= xi < W and 0 <= yi < H): continue
            if kd == 0:   stamp(dustb, xi, yi, P["r"][j], min(1.0, bm[yi, xi] * 3.0) * tw * fade * 0.9)                 # dust: only visible where light shafts pass
            elif kd == 1: stamp(emisb, xi, yi, P["r"][j] * 0.8, min(1.0, 0.25 + bm[yi, xi] * 2.5) * tw * fade)            # sparkles: emissive, feed the bloom
            else:         stamp(dustb, xi, yi, P["r"][j], 0.30 * fade * tw)                                              # fibres
        frame = frame + (255 - frame) * (dustb[..., None] * (warm / 255))
        # 7) emissive + bloom: window glass and sparkles glow; glow follows the camera
        pulse = 0.92 + 0.08 * math.sin(2 * math.pi * t / 5.0) + 0.04 * math.sin(2 * math.pi * t / 1.7)
        em = cv2.warpAffine(EMIT * pulse, Ap, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT) * 0.9 + emisb * 1.0
        frame = frame + (255 - frame) * (np.clip(em, 0, 1)[..., None] * 0.55 * EM_SCALE) * (warm / 255)                                # the emissive things themselves
        bl = bloom_of(em); frame = frame + (255 - frame) * (np.clip(bl * 0.9 * EM_SCALE, 0, 0.55)[..., None]) * (np.array([170, 225, 255], np.float32) / 255)
        if os.environ.get('DEBUG') and i == int(2.0 * FPS):
            cv2.imwrite('dbg_shafts.png', (np.clip(bm, 0, 1) * 255).astype(np.uint8)); cv2.imwrite('dbg_bloom.png', (np.clip(bl, 0, 1) * 255).astype(np.uint8))
            cv2.imwrite('dbg_emit.png', (np.clip(em, 0, 1) * 255).astype(np.uint8)); cv2.imwrite('dbg_particles.png', (np.clip(dustb + emisb, 0, 1) * 255).astype(np.uint8))
            cv2.imwrite('dbg_ao.png', (np.clip(GTAO * 3, 0, 1) * 255).astype(np.uint8)); cv2.imwrite('dbg_depth.png', (np.clip(Z / 0.6, 0, 1) * 255).astype(np.uint8))
            fl_ = np.zeros((H // 4, W // 4, 3), np.uint8); hsvf = np.zeros((H // 4, W // 4, 3), np.uint8)
            hsvf[..., 0] = ((np.arctan2(FL_Y, FL_X) + np.pi) / (2 * np.pi) * 179).astype(np.uint8); hsvf[..., 1] = 255; hsvf[..., 2] = np.clip(np.sqrt(FL_X ** 2 + FL_Y ** 2) * 120, 0, 255).astype(np.uint8)
            cv2.imwrite('dbg_flow.png', cv2.cvtColor(hsvf, cv2.COLOR_HSV2BGR)); cv2.imwrite('dbg_refl.png', np.clip(frame[1180:H], 0, 255).astype(np.uint8))

    if AUTO_EXPO and not NOFX:                                                                   # light moves brightness around, it must not ADD it: keep the average outside the window like the plain picture
        cur = float(cv2.cvtColor(np.clip(cv2.resize(frame, (W // 8, H // 8), interpolation=cv2.INTER_AREA), 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)[EXPO_OUT].mean())
        g_t = float(np.clip(EXPO_REF / max(cur, 1.0), 0.72, 1.0)); EXPO_G = g_t if EXPO_G is None else 0.9 * EXPO_G + 0.1 * g_t
        frame = frame * (1 - (1 - EXPO_G) * EXPO_W[..., None])
    ff.stdin.write(np.clip(frame, 0, 255).astype(np.uint8).tobytes())
ff.stdin.close(); ff.wait()
print("done", out)
