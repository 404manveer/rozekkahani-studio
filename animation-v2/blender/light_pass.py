"""Blender light pass (headless, CPU, free). Builds a small 3D set from the picture's layers and renders only the LIGHT:
  surface pass : soft shadows + contact occlusion from a real area light at the window (everything painted plain white)
  volume pass  : light shafts through a thin fog (everything else black)
The 2.5D engine then multiplies / adds these passes onto the clean cartoon colours.
usage: python3 light_pass.py <assetdir> <outdir> [seconds] [fps]"""
import sys, os, math, json, time
import bpy, bmesh, numpy as np
from mathutils import Vector
assets, outd = sys.argv[1], sys.argv[2]; SEC = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0; FPS = int(sys.argv[4]) if len(sys.argv) > 4 else 30
os.makedirs(outd, exist_ok=True)
meta = json.load(open(os.path.join(assets, "layers.json"))); W, H = meta["W"], meta["H"]; S = 160.0                 # pixels per metre
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from regions import GLASS_BOXES, SUN_XY                                                                                # window panes + light side (hand-made default, or REGIONS_JSON)
SX = 1.0 if SUN_XY[0] > W / 2 else -1.0                                                                            # +1: window on the right, -1: on the left
def px(x, y): return ((x - W / 2) / S, (H / 2 - y) / S)                                                           # picture pixel -> world X, Z

bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'
sc.view_settings.view_transform = 'Standard'; sc.render.image_settings.file_format = 'PNG'; sc.render.film_transparent = False
sc.cycles.max_bounces = 2; sc.cycles.diffuse_bounces = 1; sc.cycles.transparent_max_bounces = 8; sc.cycles.volume_bounces = 1
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = W / S; cam.location = (0, -12, 0); cam.rotation_euler = (math.radians(90), 0, 0)

import cv2
def mat_white(alpha_png=None, name="m"):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); dif = nt.nodes.new("ShaderNodeBsdfDiffuse"); dif.inputs[0].default_value = (0.8, 0.8, 0.8, 1)
    if alpha_png:
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = bpy.data.images.load(alpha_png); tex.interpolation = 'Linear'; tex.extension = 'CLIP'
        tr = nt.nodes.new("ShaderNodeBsdfTransparent"); mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(tex.outputs["Alpha"], mix.inputs[0]); nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(dif.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
    else: nt.links.new(dif.outputs[0], out.inputs[0])
    return m
def grid_mesh(name, x0, y0, x1, y1, nx, ny, depth_fn, uv_full=True):
    """a grid covering picture rectangle (x0,y0)-(x1,y1); returns object, base px coords"""
    me = bpy.data.meshes.new(name); bm = bmesh.new(); uvl = bm.loops.layers.uv.new("uv"); vs = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            xp = x0 + (x1 - x0) * i / nx; yp = y0 + (y1 - y0) * j / ny; X, Zw = px(xp, yp); row.append(bm.verts.new((X, depth_fn(xp, yp), Zw)))
        vs.append(row)
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
            for lp, v in zip(f.loops, (vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i])):
                lp[uvl].uv = ((v.co.x * S + W / 2) / W, 1 - (H / 2 - v.co.z * S) / H)
    bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); return ob

import cv2
depth = cv2.imread(os.path.join(assets, "depth.png"), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0
RELIEF = 1.6                                                                                                       # metres a Z of 1.0 would come forward
wall = grid_mesh("wall", 0, 0, W, H, 120, 213, lambda x, y: -float(depth[min(int(y), H - 1), min(int(x), W - 1)]) * RELIEF)
wall.data.materials.append(mat_white(None, "wall"))
char_card = grid_mesh("char", 0, 0, W, H, 1, 1, lambda x, y: -0.95); char_card.data.materials.append(mat_white(os.path.join(assets, "character.png"), "char"))
# make the png's alpha the only thing that matters: character.png is BGRA on disk, Blender reads alpha fine.
cloths = {}
for name, c in meta["cloths"].items():
    x0, y0, x1, y1 = c["bbox"]; x0 -= 10; x1 += 10; y1 += 6
    ob = grid_mesh("cloth_" + name, x0, y0, x1, y1, 14, 28, lambda x, y: -0.22); ob.data.materials.append(mat_white(os.path.join(assets, f"cloth_{name}.png"), "c" + name))
    cloths[name] = dict(ob=ob, base=[(v.co.x, v.co.y, v.co.z) for v in ob.data.vertices], bbox=(x0, y0, x1, y1), **{k: c[k] for k in ("top", "amp", "phase")})

# sunlight through the window: a SUN lamp (parallel, slightly soft) + an opaque side wall with pane-shaped openings, so the shafts and the patches on the wall are real shadows
sd = bpy.data.lights.new("sun", 'SUN'); sd.energy = float(os.environ.get("SUN", 6.0)) if GLASS_BOXES else 0.0; sd.angle = math.radians(1.2)
sun = bpy.data.objects.new("sun", sd); sc.collection.objects.link(sun); sun.location = (5 * SX, 0, 3)
SUN_DIR = Vector((-0.80 * SX, 0.30, -0.52)).normalized(); sun.rotation_euler = SUN_DIR.to_track_quat('-Z', 'Y').to_euler()
GW, GH = 560, 1600; gob_img = np.zeros((GH, GW, 4), np.float32); gob_img[..., 3] = 1.0                                  # alpha 1 = solid wall, 0 = open pane
def zpix(zm): return int((4.0 - zm) / 8.0 * GH)
def ypix(ym): return int((ym + 2.5) / 2.8 * GW)
for z_hi, z_lo in [((H / 2 - min(q[1] for q in b_)) / S, (H / 2 - max(q[1] for q in b_)) / S) for b_ in GLASS_BOXES]:  # the panes of the picture's window (picture rows -> height)
    for y_a, y_b in [(-1.75, -1.15), (-1.05, -0.45)]:                                                               # two columns, a mullion between
        gob_img[zpix(z_hi):zpix(z_lo), ypix(y_a):ypix(y_b), 3] = 0.0
gp = os.path.join(outd, "_gobo.png"); cv2.imwrite(gp, np.dstack([np.zeros((GH, GW, 3), np.uint8), (gob_img[..., 3] * 255).astype(np.uint8)]))
gme = bpy.data.meshes.new("gobo"); gbm = bmesh.new(); guv = gbm.loops.layers.uv.new("uv")
gv = [gbm.verts.new((2.35 * SX, ya, za)) for (ya, za) in [(-2.5, 4.0), (0.3, 4.0), (0.3, -4.0), (-2.5, -4.0)]]
gf = gbm.faces.new(gv)
for lp, uvv in zip(gf.loops, [(0, 1), (1, 1), (1, 0), (0, 0)]): lp[guv].uv = uvv
gbm.to_mesh(gme); gbm.free(); gobo = bpy.data.objects.new("gobo", gme); sc.collection.objects.link(gobo); gobo.visible_camera = False
gme.materials.append(mat_white(gp, "gobo"))
ld = bpy.data.lights.new("fill", 'AREA'); ld.size = 3.0; ld.energy = 60
win = bpy.data.objects.new("fill", ld); sc.collection.objects.link(win); win.location = (2.0 * SX, -4.0, 0.5)
win.rotation_euler = (Vector((-0.5 * SX, 1.0, -0.2)) ).to_track_quat('-Z', 'Y').to_euler()
bpy.data.worlds.new("w"); sc.world = bpy.data.worlds["w"]; sc.world.use_nodes = True
bg = sc.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.55, 0.52, 0.5, 1); bg.inputs[1].default_value = 0.30                # soft ambient fill

# fog volume for the shafts (only used by the volume pass)
vol = bpy.data.objects.new("fog", bpy.data.meshes.new("fogm")); bmv = bmesh.new(); bmesh.ops.create_cube(bmv, size=1.0); bmv.to_mesh(vol.data); bmv.free(); sc.collection.objects.link(vol)
vol.scale = (W / S * 1.1, 6.0, H / S * 1.1); vol.location = (0, -3.0, 0)
vm = bpy.data.materials.new("fog"); vm.use_nodes = True; vn = vm.node_tree; vn.nodes.clear(); vo = vn.nodes.new("ShaderNodeOutputMaterial"); vs_ = vn.nodes.new("ShaderNodeVolumeScatter")
vs_.inputs["Density"].default_value = float(os.environ.get("FOG", 0.05)); vs_.inputs["Anisotropy"].default_value = 0.35; vn.links.new(vs_.outputs[0], vo.inputs["Volume"]); vol.data.materials.append(vm)

def set_cloth(t):
    gust = 0.62 + 0.30 * math.sin(2 * math.pi * t / 5.2 + 0.4) + 0.14 * math.sin(2 * math.pi * t / 1.9)
    for name, c in cloths.items():
        x0, y0, x1, y1 = c["bbox"]
        for v, (bx, by, bz) in zip(c["ob"].data.vertices, c["base"]):
            yp = H / 2 - bz * S; s = min(max((yp - c["top"]) / max(1.0, (y1 - c["top"] - 30)), 0), 1)
            wave = math.sin(2 * math.pi * (t / 2.3 - 0.55 * s) + c["phase"]) + 0.35 * math.sin(2 * math.pi * (t / 1.1 - 1.1 * s) + 2 * c["phase"])
            v.co.x = bx + c["amp"] * gust * (s ** 1.35) * wave / S; v.co.y = by - 0.10 * s * abs(wave) * c["amp"] / 10
        c["ob"].data.update()

EXPO = {'surface': float(os.environ.get('EXPO_SURF', -1.0)), 'volume': float(os.environ.get('EXPO_VOL', 1.0))}
def render(kind, path, rw, rh, samples):
    sc.render.resolution_x, sc.render.resolution_y = rw, rh; sc.cycles.samples = samples
    vol.hide_render = (kind != "volume"); win.hide_render = (kind == "volume")
    for ob in (wall, char_card) + tuple(c["ob"] for c in cloths.values()): ob.hide_render = False
    if kind == "volume":
        sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.0                           # no ambient fill: shafts only
        for ob in [wall, char_card] + [c["ob"] for c in cloths.values()]:                               # surfaces become black holdouts so only the fog's light remains
            for sl in ob.material_slots:
                nt = sl.material.node_tree; sl.material["_orig_out"] = 1
                for n in nt.nodes:
                    if n.type == 'BSDF_DIFFUSE': n.inputs[0].default_value = (0, 0, 0, 1)
    else:
        sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.30
        for ob in [wall, char_card] + [c["ob"] for c in cloths.values()]:
            for sl in ob.material_slots:
                for n in sl.material.node_tree.nodes:
                    if n.type == 'BSDF_DIFFUSE': n.inputs[0].default_value = (0.8, 0.8, 0.8, 1)
    sc.view_settings.exposure = EXPO[kind]; sc.render.filepath = path; bpy.ops.render.render(write_still=True)

KEYS = int(os.environ.get("KEYS", 0)); PERIOD = float(os.environ.get("KEY_PERIOD", 4.6))          # KEYS=K: only K key frames over one motion cycle (cheap); the engine loops + blends them
N = KEYS if KEYS else max(1, int(SEC * FPS)); F0 = int(os.environ.get('FRAME0', 0)); t0 = time.time()
if KEYS: json.dump(dict(times=[k * PERIOD / KEYS for k in range(KEYS)], period=PERIOD), open(os.path.join(outd, "keys.json"), "w"))
for i in range(F0, F0 + N):
    t = (i * PERIOD / KEYS) if KEYS else i / FPS; set_cloth(t); a = time.time()
    render("surface", os.path.join(outd, f"surf_{i:04d}.png"), W // 2, H // 2, 24)
    b = time.time(); render("volume", os.path.join(outd, f"vol_{i:04d}.png"), W // 4, H // 4, 48)
    print(f"frame {i}: surface {b - a:.1f}s, volume {time.time() - b:.1f}s", flush=True)
print("total", round(time.time() - t0, 1), "s")
