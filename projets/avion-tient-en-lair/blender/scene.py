# Plan test : l'avion sur la piste, rendu Blender (Cycles, GPU).
# blender -b -P scene.py -- --images 0,60,120   (images fixes)   |   -- --anim (5 s)
import bpy, bmesh, math, sys, random
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = "/home/jremy/montage/projets/avion-tient-en-lair/blender/rendu/"
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "CUDA"; pr.get_devices()
for d in pr.devices: d.use = d.type == "CUDA"
sc.cycles.device = "GPU"; sc.cycles.samples = 48; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
sc.render.fps = 30; sc.frame_start, sc.frame_end = 0, 149
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"; sc.view_settings.exposure = -1.1

def mat(name, col, rough=.5, metal=0., spec=.5):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    return m
hexc = lambda h: tuple(((int(h[i:i+2], 16) / 255) ** 2.2) for i in (0, 2, 4))
M = {k: mat(k, hexc(v[0]), v[1], v[2]) for k, v in {
    "blanc": ("F4F5F2", .35, 0), "orange": ("FF6B2C", .4, 0), "gris": ("B9C0C8", .35, .6), "vitre": ("1B2A3A", .1, 0),
    "piste": ("4A4F57", .85, 0), "ligne": ("F2F2F2", .7, 0), "herbe": ("6DB75A", .9, 0), "herbe2": ("57A04A", .9, 0),
    "tronc": ("7A5236", .8, 0), "feuille": ("3E9A4C", .8, 0), "feuille2": ("5DB058", .8, 0), "pneu": ("1E1F22", .7, 0)}.items()}

def obj(mesh, name, m, loc=(0, 0, 0), smooth=True):
    o = bpy.data.objects.new(name, mesh); sc.collection.objects.link(o); o.location = loc
    if m: o.data.materials.append(m)
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    return o
def prim(kind, name, m, **kw):
    getattr(bpy.ops.mesh, "primitive_" + kind + "_add")(**kw); o = bpy.context.object; o.name = name
    if m: o.data.materials.append(m)
    return o
def subsurf(o, lv=2):
    md = o.modifiers.new("s", "SUBSURF"); md.levels = md.render_levels = lv; bpy.ops.object.shade_smooth() if bpy.context.object == o else None
    for p in o.data.polygons: p.use_smooth = True

# ---------- avion de ligne (axe Y vers l'avant, unités : mètres ~ A320) ----------
avion = bpy.data.objects.new("avion", None); sc.collection.objects.link(avion)
def child(o): o.parent = avion; return o
# fuselage : profil de révolution
prof = [(-18.5, .05), (-18.2, .9), (-17.4, 1.55), (-16, 1.95), (-14, 2.0), (12, 2.0), (14, 1.85), (16, 1.45), (17.6, .9), (18.4, .45)]
bm = bmesh.new(); N = 32; rings = []
for y, r in prof:
    zoff = 0.9 * max(0, (y - 12) / 6.4)  # la queue remonte
    ring = [bm.verts.new((r * math.cos(2 * math.pi * i / N), -y, r * math.sin(2 * math.pi * i / N) * (1.0 if y > -15 else .95) + zoff)) for i in range(N)]
    rings.append(ring)
for a, b in zip(rings, rings[1:]):
    for i in range(N): bm.faces.new((a[i], a[(i + 1) % N], b[(i + 1) % N], b[i]))
bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
me = bpy.data.meshes.new("fus"); bm.to_mesh(me); fus = child(obj(me, "fuselage", M["blanc"]))
md = fus.modifiers.new("s", "SUBSURF"); md.levels = md.render_levels = 1
# bande orange et hublots du cockpit
cock = child(prim("uv_sphere", "cockpit", M["vitre"], radius=1, location=(0, -16.6, .95))); cock.scale = (1.35, .9, .35); cock.rotation_euler.x = .35
# ailes : profil épais, flèche, dièdre
def aile(cote, span, root, tip, sweep, y0, z0, dihedral, thick, m, name):
    bm = bmesh.new(); sec = []
    for t, chord in ((0, root), (1, tip)):
        x = cote * (1.9 + span * t); yl = y0 + sweep * t; z = z0 + span * t * math.tan(dihedral)
        pts = []
        for k in range(12):
            u = k / 11; yy = yl + chord * u; tt = thick * chord * 5 * (0.2969 * math.sqrt(u) - 0.126 * u - 0.3516 * u * u + 0.2843 * u ** 3 - 0.1015 * u ** 4)
            pts.append((x, yy, z + tt + .04 * chord * math.sin(math.pi * u)))
        for k in range(10, 0, -1):
            u = k / 11; yy = yl + chord * u; tt = thick * chord * 5 * (0.2969 * math.sqrt(u) - 0.126 * u - 0.3516 * u * u + 0.2843 * u ** 3 - 0.1015 * u ** 4)
            pts.append((x, yy, z - tt + .04 * chord * math.sin(math.pi * u)))
        sec.append([bm.verts.new(p) for p in pts])
    n = len(sec[0])
    for i in range(n): bm.faces.new((sec[0][i], sec[0][(i + 1) % n], sec[1][(i + 1) % n], sec[1][i]) if cote > 0 else (sec[0][i], sec[1][i], sec[1][(i + 1) % n], sec[0][(i + 1) % n]))
    bm.faces.new(sec[0] if cote < 0 else sec[0][::-1]); bm.faces.new(sec[1][::-1] if cote < 0 else sec[1])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); return child(obj(me, name, m))
for c in (1, -1):
    aile(c, 15.5, 6.2, 1.7, 5.5, -3.5, -1.2, math.radians(5), .12, M["blanc"], "aile%d" % c)
    aile(c, 5.8, 3.2, 1.3, 2.6, 13.6, .9, math.radians(4), .10, M["blanc"], "stab%d" % c)
    # moteur
    nac = child(prim("cylinder", "moteur%d" % c, M["gris"], vertices=32, radius=1.0, depth=4.2, location=(c * 5.6, -4.6, -2.25), rotation=(math.pi / 2, 0, 0)))
    for p in nac.data.polygons: p.use_smooth = True
    ent = child(prim("torus", "entree%d" % c, M["blanc"], major_radius=1.0, minor_radius=.14, location=(c * 5.6, -6.7, -2.25), rotation=(math.pi / 2, 0, 0)))
    for p in ent.data.polygons: p.use_smooth = True
    fan = child(prim("cylinder", "fan%d" % c, M["vitre"], vertices=32, radius=.9, depth=.1, location=(c * 5.6, -6.5, -2.25), rotation=(math.pi / 2, 0, 0)))
    py = child(prim("cube", "mat%d" % c, M["blanc"], size=1, location=(c * 5.6, -4.0, -1.45))); py.scale = (.25, 2.6, .9)
# dérive (orange)
bm = bmesh.new(); pts = [(0, 12.8, 1.6), (0, 17.6, 1.6), (0, 18.9, 7.8), (0, 16.9, 7.8)]
vs = [bm.verts.new((x - .18, y, z)) for x, y, z in pts] + [bm.verts.new((x + .18, y, z)) for x, y, z in pts]
for f in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)): bm.faces.new([vs[i] for i in f])
me = bpy.data.meshes.new("derive"); bm.to_mesh(me); child(obj(me, "derive", M["orange"], smooth=False))
# hublots
for i in range(22):
    for c in (1, -1):
        h = child(prim("uv_sphere", "hublot", M["vitre"], radius=.16, location=(c * 1.97, -12.5 + i * 1.05, .55))); h.scale = (.3, .8, 1)
# train d'atterrissage
for x, y in ((0, -14.5), (2.6, 1), (-2.6, 1)):
    for dx in (-.35, .35):
        r = child(prim("cylinder", "roue", M["pneu"], vertices=24, radius=.55, depth=.35, location=(x + dx, y, -3.35), rotation=(0, math.pi / 2, 0)))
        for p in r.data.polygons: p.use_smooth = True
    j = child(prim("cylinder", "jambe", M["gris"], vertices=12, radius=.12, depth=1.6, location=(x, y, -2.5)))
avion.location = (0, 0, 3.9)

# ---------- décor ----------
g = prim("plane", "sol", M["herbe"], size=3000)
dis = g.modifiers.new("d", "DISPLACE"); tex = bpy.data.textures.new("n", "CLOUDS"); tex.noise_scale = 60; dis.texture = tex; dis.strength = 3
sub = g.modifiers.new("sub", "SUBSURF"); sub.subdivision_type = "SIMPLE"; sub.levels = sub.render_levels = 6
pi_ = prim("cube", "piste", M["piste"], size=1, location=(0, 0, .05)); pi_.scale = (45, 1600, .4)
for i in range(60): l = prim("cube", "ligne", M["ligne"], size=1, location=(0, -400 + i * 30, .26)); l.scale = (.9, 12, .02)
for s in (1, -1):
    b = prim("cube", "bord", M["ligne"], size=1, location=(s * 21, 0, .26)); b.scale = (.6, 1600, .02)
    for i in range(140):
        x = s * (40 + random.random() ** 1.5 * 260); y = -500 + random.random() * 1300; k = .8 + random.random() * 1.2
        t = prim("cylinder", "tronc", M["tronc"], vertices=6, radius=.45 * k, depth=3 * k, location=(x, y, 1.5 * k))
        f = prim("ico_sphere", "arbre", M["feuille" if random.random() < .5 else "feuille2"], subdivisions=1, radius=3.4 * k, location=(x, y, 5 * k))
# ciel physique + soleil
w = bpy.data.worlds.new("ciel"); sc.world = w; w.use_nodes = True; nt = w.node_tree
sky = nt.nodes.new("ShaderNodeTexSky")
try: sky.sky_type = "NISHITA"
except Exception: pass
for k, v in (("sun_elevation", math.radians(38)), ("sun_rotation", math.radians(140)), ("altitude", 200), ("air_density", 1.2), ("dust_density", 1.5)):
    if hasattr(sky, k): setattr(sky, k, v)
bg = nt.nodes["Background"]; bg.inputs["Strength"].default_value = .22; nt.links.new(sky.outputs[0], bg.inputs[0])
sun = bpy.data.lights.new("soleil", "SUN"); sun.energy = 3.2; sun.angle = math.radians(2.5)
so = bpy.data.objects.new("soleil", sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(52), 0, math.radians(140))
sc.render.film_transparent = False

# ---------- animation : l'avion roule, caméra basse qui l'accompagne ----------
for f, y in ((0, 60), (149, -60)):
    avion.location.y = y; avion.keyframe_insert("location", frame=f)
for fc in avion.animation_data.action.fcurves if hasattr(avion.animation_data.action, "fcurves") else []:
    for k in fc.keyframe_points: k.interpolation = "LINEAR"
cam = bpy.data.cameras.new("cam"); cam.lens = 28; cam.dof.use_dof = True; cam.dof.aperture_fstop = 8
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cible = bpy.data.objects.new("cible", None); sc.collection.objects.link(cible); cible.parent = avion; cible.location = (0, 0, -1)
tc = co.constraints.new("TRACK_TO"); tc.target = cible; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
cam.dof.focus_object = cible
co.parent = avion
for f, loc in ((0, (-26, -50, 1.5)), (149, (-34, -38, 3.5))):
    co.location = loc; co.keyframe_insert("location", frame=f)
cible.location = (0, -6, 1.5)
sc.render.filepath = OUT + ("anim/" if "--anim" in args else "img_")
sc.render.image_settings.file_format = "PNG"
if "--anim" in args:
    bpy.ops.render.render(animation=True)
else:
    for fr in ([int(x) for x in args[args.index("--images") + 1].split(",")] if "--images" in args else [0]):
        sc.frame_set(fr); sc.render.filepath = OUT + "img_%03d" % fr; bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath("//") + "scene.blend") if False else None
