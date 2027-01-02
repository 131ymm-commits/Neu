"""Кросс-база, проба цепочки «сцена кодом → рендер на раннере → mp4» (слова автора 13.12.2026: «делай генерацию ии. не нужно ничего снимать»;
«или блендер сделает сцену»). Сцена: «Ной — головы думают вместе»: четыре головы-сферы вокруг мозолистого тела, по очереди вспыхивают.
Запуск: blender -b -P crossbase/blender_demo.py -- <папка> [кадров]. Пишет кадры PNG в <папка>/frames/."""
import bpy, math, os, sys

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(argv[0]); N = int(argv[1]) if len(argv) > 1 else 96
os.makedirs(os.path.join(OUT, "frames"), exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 24; sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 960, 540, 100
sc.frame_start, sc.frame_end = 1, N; sc.render.fps = 24
sc.render.image_settings.file_format = "PNG"; sc.render.filepath = os.path.join(OUT, "frames", "")

w = bpy.data.worlds.new("мир"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.01, 0.015, 0.035, 1); bg.inputs[1].default_value = 1.0


def material(name, rgb, emit=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = 0.35
    ec = "Emission Color" if "Emission Color" in b.inputs else "Emission"  # 4.x и 3.x
    b.inputs[ec].default_value = (*rgb, 1); b.inputs["Emission Strength"].default_value = emit
    return m, b.inputs["Emission Strength"]


def sphere(loc, r, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=48, ring_count=24)
    o = bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.append(mat); return o


def link(a, b, r, mat):  # тонкий цилиндр между точками a и b
    d = [b[i] - a[i] for i in range(3)]; L = math.sqrt(sum(x * x for x in d))
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=L, location=[(a[i] + b[i]) / 2 for i in range(3)], vertices=24)
    o = bpy.context.object; o.rotation_euler = (0, math.acos(d[2] / L), math.atan2(d[1], d[0])); o.data.materials.append(mat); return o


core_m, core_e = material("мозолистое тело", (0.95, 0.75, 0.3), 1.5)
sphere((0, 0, 0), 0.55, core_m)
names = ["формалист", "интуит", "скептик", "инженер"]
cols = [(0.3, 0.55, 1.0), (0.95, 0.35, 0.6), (0.4, 0.9, 0.5), (0.95, 0.6, 0.2)]
wire_m, _ = material("связь", (0.6, 0.7, 0.9), 0.4)
pulses = []
for k, (nm, c) in enumerate(zip(names, cols)):
    ang = math.pi / 4 + k * math.pi / 2; p = (2.1 * math.cos(ang), 2.1 * math.sin(ang), 0.35 * (-1) ** k)
    m, e = material(nm, c, 0.2); sphere(p, 0.38, m); link((0, 0, 0), p, 0.035, wire_m); pulses.append(e)
for k, e in enumerate(pulses):  # головы вспыхивают по очереди, потом все вместе
    seg = N / 6
    for f, v in [(1, .2), (seg * (k + 1) - seg / 2, .2), (seg * (k + 1), 6.), (seg * (k + 1) + seg / 2, .2), (N - seg, .2), (N - seg / 3, 5.), (N, 5.)]:
        e.default_value = v; e.keyframe_insert("default_value", frame=max(1, int(f)))

font = None
for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
    if os.path.exists(path): font = bpy.data.fonts.load(path); break
txt_m, _ = material("надпись", (0.92, 0.94, 1.0), 2.0)
for body, size, z in [("Ной", 0.9, 1.75), ("головы думают вместе" if font else "heads think together", 0.32, -1.55)]:
    bpy.ops.object.text_add(location=(0, 0, z)); t = bpy.context.object; t.data.body = body; t.data.size = size
    t.data.align_x = "CENTER"; t.data.align_y = "CENTER"; t.data.extrude = 0.03; t.rotation_euler = (math.pi / 2, 0, 0)
    if font: t.data.font = font
    t.data.materials.append(txt_m)

bpy.ops.object.empty_add(location=(0, 0, 0)); pivot = bpy.context.object
bpy.ops.object.camera_add(location=(0, -7.5, 1.2)); cam = bpy.context.object; sc.camera = cam
cam.data.lens = 35; cam.parent = pivot
con = cam.constraints.new("TRACK_TO"); con.target = pivot; con.track_axis = "TRACK_NEGATIVE_Z"; con.up_axis = "UP_Y"
for f, a in [(1, -0.45), (N, 0.45)]:  # камера плавно обходит сцену на ±26°, надписи остаются читаемыми
    pivot.rotation_euler = (0, 0, a); pivot.keyframe_insert("rotation_euler", frame=f)
bpy.ops.object.light_add(type="AREA", location=(0, -4, 5)); L = bpy.context.object; L.data.energy = 600; L.data.size = 5
bpy.ops.object.light_add(type="SUN", location=(3, 3, 6)); bpy.context.object.data.energy = 1.5
bpy.ops.render.render(animation=True)
print("кадров:", len(os.listdir(os.path.join(OUT, "frames"))))
