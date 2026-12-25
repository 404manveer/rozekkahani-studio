"""Alpha matte helpers for the V2 experiment (OpenCV only).
refine_matte(): hard mask -> soft anti-aliased alpha that follows the picture's own edge, + colour decontamination."""
import cv2, numpy as np
def refine_matte(im, m, band=5, tighten=0.52, grow=0):
    k = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r))
    g = im.astype(np.float32) / 255
    coarse = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 2.0)
    gf = cv2.ximgproc.guidedFilter(g, coarse, 5, 1e-3)
    a = np.clip((gf - tighten) / 0.22 + 0.5, 0, 1)                    # steeper edge, centred a little inside
    core = cv2.erode(m, k(2 * band + 1)); outer = cv2.dilate(m, k(2 * band + 1))
    a = np.where(core > 0, 1.0, a); a = np.where(outer > 0, a, 0.0).astype(np.float32)
    # colour decontamination: edge pixels borrow colour from the solid interior (normalised blur of the core)
    c = (core > 0).astype(np.float32)
    num = cv2.GaussianBlur(im.astype(np.float32) * c[..., None], (0, 0), 4); den = cv2.GaussianBlur(c, (0, 0), 4)[..., None]
    fg = num / np.maximum(den, 1e-4)
    w = np.clip((1 - a) * 1.0 + (1 - c) * 0.0, 0, 1)[..., None] * (a[..., None] > 0)       # how much to replace
    w = np.clip(w * 4, 0, 1) * (den > 0.02)
    rgb = im.astype(np.float32) * (1 - w) + fg * w
    return a, rgb
