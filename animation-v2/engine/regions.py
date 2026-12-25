# Hand-marked regions on the 720x1280 tailor-shop picture (step-1 benchmark only; later these come from automatic masks).
CLOTHS = {
 "green":  dict(poly=[(140,262),(165,262),(176,290),(188,340),(198,420),(192,436),(163,442),(147,385),(141,300)], top=262, amp=8.0, phase=0.0),
 "orange": dict(poly=[(556,165),(600,165),(613,225),(603,290),(578,296),(552,284),(548,225)],          top=165, amp=10.0, phase=1.7),
 "blue":   dict(poly=[(612,168),(641,168),(646,230),(632,262),(613,250)],                              top=168, amp=8.0, phase=3.1),

 "tl_green": dict(poly=[(0,152),(30,158),(42,200),(58,232),(50,278),(12,268),(0,236)], top=152, amp=5.0, phase=2.2),
 "lamp":     dict(poly=[(560,350),(580,350),(614,452),(624,482),(598,490),(586,464),(556,372)], top=350, amp=6.0, phase=0.9),
}
# window glass (right edge of the picture); beams leave it toward lower-left
WINDOW = [(662,338),(720,325),(720,570),(668,560)]

# ---- other picture-specific numbers that used to be hard-coded in the engine (defaults = tailor-shop benchmark) ----
GLASS_BOXES = [[(698,95),(720,95),(720,240),(698,240)], [(698,290),(720,290),(720,470),(698,470)], [(698,480),(720,480),(720,566),(698,566)]]
SHAFT_SRC = [(655,250),(720,235),(720,640),(662,630)]      # where the light shafts start
SUN_XY = (748.0, 440.0)                                     # light position (outside the picture edge), picture pixels
SUN_DIR = (-0.60, 0.80)                                     # direction the light travels (x, y)
CHAR_CUT = (1060, 128)                                      # (y, x): zero the character mask below y and left of x (stool spill); None = off
DEPTH_PLANES = [([(573,0),(720,0),(720,400),(573,400)],0.18), ([(0,0),(140,0),(140,460),(0,460)],0.22), ([(0,640),(215,640),(215,1000),(0,1000)],0.30),
                ([(530,520),(720,500),(720,940),(530,940)],0.30), ([(653,853),(720,853),(720,1280),(653,1280)],0.50), ([(0,980),(98,1010),(112,1280),(0,1280)],0.55),
                ([(640,987),(720,987),(720,1280),(640,1280)],0.55)]
DEPTH_AUTO_CLOTH_Z = 0.0                                    # >0: every cloth is a plane this far in front of the wall (used by automatic regions)
REGIONS_SOURCE = "hand-made (tailor shop benchmark)"

import os as _os, json as _json
if _os.environ.get("REGIONS_JSON"):                         # automatic regions override everything above
    _d = _json.load(open(_os.environ["REGIONS_JSON"]))
    CLOTHS = {k: dict(poly=[tuple(p) for p in v["poly"]], top=v["top"], amp=v["amp"], phase=v["phase"]) for k, v in _d["cloths"].items()}
    WINDOW = [tuple(p) for p in _d["window"]]
    GLASS_BOXES = [[tuple(p) for p in b] for b in _d["glass_boxes"]]
    SHAFT_SRC = [tuple(p) for p in _d["shaft_src"]]
    SUN_XY = tuple(_d["sun_xy"]); SUN_DIR = tuple(_d["sun_dir"]); CHAR_CUT = _d.get("char_cut")
    DEPTH_PLANES = [([tuple(p) for p in pts], z) for pts, z in _d.get("depth_planes", [])]
    DEPTH_AUTO_CLOTH_Z = _d.get("cloth_z", 0.10); REGIONS_SOURCE = _d.get("source", "automatic")
