# Film complet « Comment un avion tient en l'air » — Blender (Cycles GPU), piloté image par image, calé sur la voix.
# blender -b -P film.py -- --images 30,600,1500   |   -- --anim [--from N --to M]
import bpy, bmesh, math, sys, random, json, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
arg = lambda k, d=None: args[args.index(k) + 1] if k in args else d
OUT = HERE + "/rendu/"
FPS, DUR = 30, 97.0
MAP = json.load(open(HERE + "/map.json"))
def to_old(t):
    for a, b in zip(MAP, MAP[1:]):
        if t <= b[1]: return a[0] + (t - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
    a, b = MAP[-2], MAP[-1]; return a[0] + (t - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "CUDA"; pr.get_devices()
for d in pr.devices: d.use = d.type == "CUDA"
cy = sc.cycles; cy.device = os.environ.get("DEVICE", "GPU"); cy.samples = 14; cy.use_denoising = True; cy.use_adaptive_sampling = True
cy.max_bounces = 4; cy.denoiser = "OPENIMAGEDENOISE"; cy.denoising_use_gpu = os.environ.get("DEVICE", "GPU") == "GPU"; cy.use_light_tree = False; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 4; cy.transparent_max_bounces = 6
sc.render.use_persistent_data = True
cy.use_auto_tile = True; cy.tile_size = 512
sc.render.resolution_x, sc.render.resolution_y = (1920, 1080) if os.environ.get("WIDE") else (1080, 1920)
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 0, int(DUR * FPS) - 1
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"; sc.view_settings.exposure = -0.2

cl = lambda x, a=0., b=1.: max(a, min(b, x))
ss = lambda x: (lambda y: y * y * (3 - 2 * y))(cl(x))
seg = lambda t, a, b: ss((t - a) / (b - a))
lerp = lambda a, b, u: a + (b - a) * u

def mat(name, col, rough=.5, metal=0., emit=0., alpha=1.):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if emit: b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = emit
    if alpha < 1: b.inputs["Alpha"].default_value = alpha
    return m
hexc = lambda h: tuple(((int(h[i:i+2], 16) / 255) ** 2.2) for i in (0, 2, 4))
M = {k: mat(k, hexc(v[0]), *v[1:]) for k, v in {
    "blanc": ("F4F5F2", .3), "orange": ("FF6B2C", .4), "gris": ("B9C0C8", .3, .7), "vitre": ("1B2A3A", .08),
    "piste": ("454A52", .85), "ligne": ("F2F2F2", .7), "herbe": ("6DB75A", .95), "tronc": ("7A5236", .8),
    "feuille": ("3E9A4C", .8), "feuille2": ("5DB058", .8), "feuille3": ("2F8442", .8), "pneu": ("1E1F22", .7), "nuage": ("FFFFFF", .95),
    "jaune": ("FFC21A", .35), "aileLab": ("4A5C72", .3, .2), "fil": ("2F7DE1", .3, 0, 2.5), "filOr": ("FF6B2C", .3, 0, 3.0),
    "point": ("FFFFFF", .2, 0, 4.0), "fleche": ("FF6B2C", .35), "flecheB": ("2F7DE1", .35), "flecheN": ("10223A", .4),
    "studio": ("D9ECFF", .9), "presH": ("5AA8FF", .2, 0, .6, .35), "presB": ("FF6B6B", .2, 0, .6, .35)}.items()}
for k in ("presH", "presB"): M[k].blend_method = "BLEND" if hasattr(M[k], "blend_method") else None

def obj(mesh, name, m=None, parent=None, smooth=True):
    o = bpy.data.objects.new(name, mesh); sc.collection.objects.link(o)
    if m: o.data.materials.append(m)
    if smooth and hasattr(mesh, "polygons"):
        for p in mesh.polygons: p.use_smooth = True
    if parent: o.parent = parent
    return o
def prim(kind, name, m=None, parent=None, smooth=True, **kw):
    getattr(bpy.ops.mesh, "primitive_" + kind + "_add")(**kw); o = bpy.context.object; o.name = name
    if m: o.data.materials.append(m)
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    if parent: o.parent = parent
    return o
def empty(name, parent=None):
    o = bpy.data.objects.new(name, None); sc.collection.objects.link(o)
    if parent: o.parent = parent
    return o

# ================= AVION DE LIGNE =================
def airliner(name, body_mat, accent):
    root = empty(name); parts = {"flaps": [], "gear": []}
    prof = [(-18.5, .05), (-18.2, .9), (-17.4, 1.55), (-16, 1.95), (-14, 2.0), (12, 2.0), (14, 1.85), (16, 1.45), (17.6, .9), (18.4, .45)]
    bm = bmesh.new(); N = 32; rings = []
    for y, r in prof:
        zoff = .9 * max(0, (y - 12) / 6.4)
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / N), -y, r * math.sin(2 * math.pi * i / N) + zoff)) for i in range(N)])
    for a, b in zip(rings, rings[1:]):
        for i in range(N): bm.faces.new((a[i], a[(i + 1) % N], b[(i + 1) % N], b[i]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    me = bpy.data.meshes.new(name + "fus"); bm.to_mesh(me); f = obj(me, name + "fus", body_mat, root)
    md = f.modifiers.new("s", "SUBSURF"); md.levels = md.render_levels = 1
    # liseré orange sous les hublots
    bm = bmesh.new(); A = []
    for y in (-14.5, 11.5):
        A.append([bm.verts.new((s * 2.02 * math.cos(a), -y, 2.02 * math.sin(a))) for s in (1, -1) for a in (-.05, .07)])
    for s in (0, 2):
        bm.faces.new((A[0][s], A[0][s + 1], A[1][s + 1], A[1][s]))
    me = bpy.data.meshes.new(name + "lis"); bm.to_mesh(me); obj(me, name + "lis", accent, root, False)
    c = prim("uv_sphere", name + "cockpit", M["vitre"], root, radius=1, location=(0, -16.6, .95)); c.scale = (1.35, .9, .35); c.rotation_euler.x = .35
    def wing(side, span, rc, tc, sweep, y0, z0, dih, thick, m, nm):
        bm = bmesh.new(); sec = []
        for t, ch in ((0, rc), (1, tc)):
            x = side * (1.9 + span * t); yl = y0 + sweep * t; z = z0 + span * t * math.tan(dih); pts = []
            for k in list(range(12)) + list(range(10, 0, -1)):
                u = k / 11; th = thick * ch * 5 * (0.2969 * math.sqrt(u) - 0.126 * u - 0.3516 * u * u + 0.2843 * u ** 3 - 0.1015 * u ** 4)
                pts.append((x, yl + ch * u, z + (th if len(pts) < 12 else -th) + .04 * ch * math.sin(math.pi * u)))
            sec.append([bm.verts.new(p) for p in pts])
        n = len(sec[0])
        for i in range(n):
            q = (sec[0][i], sec[0][(i + 1) % n], sec[1][(i + 1) % n], sec[1][i]); bm.faces.new(q if side > 0 else q[::-1])
        bm.faces.new(sec[0] if side < 0 else sec[0][::-1]); bm.faces.new(sec[1][::-1] if side < 0 else sec[1])
        me = bpy.data.meshes.new(nm); bm.to_mesh(me); return obj(me, nm, m, root)
    for s in (1, -1):
        wing(s, 15.5, 6.2, 1.7, 5.5, -3.5, -1.2, math.radians(5), .12, body_mat, name + "aile%d" % s)
        wing(s, 5.8, 3.2, 1.3, 2.6, 13.6, .9, math.radians(4), .10, body_mat, name + "stab%d" % s)
        n = prim("cylinder", name + "mot", M["gris"], root, vertices=32, radius=1.0, depth=4.2, location=(s * 5.6, -4.6, -2.25), rotation=(math.pi / 2, 0, 0))
        prim("torus", name + "ent", body_mat, root, major_radius=1.0, minor_radius=.14, location=(s * 5.6, -6.7, -2.25), rotation=(math.pi / 2, 0, 0))
        prim("cylinder", name + "fan", M["vitre"], root, vertices=32, radius=.9, depth=.1, location=(s * 5.6, -6.5, -2.25), rotation=(math.pi / 2, 0, 0))
        p = prim("cube", name + "mat", body_mat, root, size=1, location=(s * 5.6, -4.0, -1.45)); p.scale = (.25, 2.6, .9)
        # volet (pivot au bord de fuite)
        piv = empty(name + "pivot%d" % s, root); piv.location = (s * 7.5, 2.0, -.85)
        fl = prim("cube", name + "volet%d" % s, accent, piv, size=1, location=(0, .9, 0)); fl.scale = (9.0, 1.8, .14)
        parts["flaps"].append(piv)
    bm = bmesh.new(); pts = [(0, 12.8, 1.6), (0, 17.6, 1.6), (0, 18.9, 7.8), (0, 16.9, 7.8)]
    vs = [bm.verts.new((x - .18, y, z)) for x, y, z in pts] + [bm.verts.new((x + .18, y, z)) for x, y, z in pts]
    for fc in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)): bm.faces.new([vs[i] for i in fc])
    me = bpy.data.meshes.new(name + "der"); bm.to_mesh(me); obj(me, name + "der", accent, root, False)
    for i in range(22):
        for s in (1, -1):
            h = prim("uv_sphere", name + "hub", M["vitre"], root, segments=10, ring_count=6, radius=.16, location=(s * 1.97, -12.5 + i * 1.05, .6)); h.scale = (.3, .8, 1)
    for x, y in ((0, -14.5), (2.6, 1), (-2.6, 1)):
        for dx in (-.35, .35):
            parts["gear"].append(prim("cylinder", name + "roue", M["pneu"], root, vertices=20, radius=.55, depth=.35, location=(x + dx, y, -3.35), rotation=(0, math.pi / 2, 0)))
        parts["gear"].append(prim("cylinder", name + "jambe", M["gris"], root, vertices=10, radius=.12, depth=1.6, location=(x, y, -2.5)))
    return root, parts

avion, AP = airliner("A", M["blanc"], M["orange"])
voltige, VP = airliner("V", M["jaune"], M["orange"]); voltige.scale = (.45, .45, .45)

# ================= DÉCOR (aéroport, campagne, nuages) =================
g = prim("plane", "sol", M["herbe"], size=14000, smooth=False)
dis = g.modifiers.new("d", "DISPLACE"); tx = bpy.data.textures.new("n", "CLOUDS"); tx.noise_scale = 300; dis.texture = tx; dis.strength = 10
sb = g.modifiers.new("sub", "SUBSURF"); sb.subdivision_type = "SIMPLE"; sb.levels = sb.render_levels = 7
# variation de l'herbe (bruit de couleur)
nt = M["herbe"].node_tree; nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = .004
rp = nt.nodes.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (*hexc("4E9A44"), 1); rp.color_ramp.elements[1].color = (*hexc("8CCB6A"), 1)
nt.links.new(nz.outputs["Fac"], rp.inputs["Fac"]); nt.links.new(rp.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
pi_ = prim("cube", "piste", M["piste"], size=1, location=(0, -200, .05), smooth=False); pi_.scale = (45, 1400, .4)
for i in range(46): l = prim("cube", "axe", M["ligne"], size=1, location=(0, -880 + i * 30, .26), smooth=False); l.scale = (.9, 12, .02)
for s in (1, -1):
    b = prim("cube", "bord", M["ligne"], size=1, location=(s * 21, -200, .26), smooth=False); b.scale = (.6, 1400, .02)
    for k in range(8): z = prim("cube", "seuil", M["ligne"], size=1, location=(s * (4 + k * 2.1), 420, .26), smooth=False); z.scale = (1.2, 30, .02)
trees = []
for s in (1, -1):
    for i in range(150):
        x = s * (38 + random.random() ** 1.6 * 300); y = -800 + random.random() * 1300; k = .8 + random.random() * 1.3
        prim("cylinder", "tronc", M["tronc"], vertices=6, radius=.45 * k, depth=3 * k, location=(x, y, 1.5 * k), smooth=False)
        prim("ico_sphere", "arbre", M[random.choice(("feuille", "feuille2", "feuille3"))], subdivisions=1, radius=3.4 * k, location=(x, y, 5 * k), smooth=False)
# hangar
h = prim("cube", "hangar", M["blanc"], size=1, location=(-95, 140, 9), smooth=False); h.scale = (40, 60, 18)
hr = prim("cylinder", "toit", M["orange"], vertices=24, radius=20, depth=60, location=(-95, 140, 18), rotation=(math.pi / 2, 0, 0)); hr.scale = (1, 1, 1)
tour = prim("cylinder", "tour", M["blanc"], vertices=16, radius=3, depth=30, location=(-70, 60, 15), smooth=False)
prim("cylinder", "vigie", M["vitre"], vertices=16, radius=5, depth=4, location=(-70, 60, 31), smooth=False)
# nuages (altitude 120-190)
for i in range(70):
    c = empty("nuage%d" % i); c.location = ((random.random() - .5) * 700, 300 - random.random() * 1100, 120 + random.random() * 70)
    for k in range(5):
        r = 7 + random.random() * 7
        prim("ico_sphere", "bulle", M["nuage"], c, subdivisions=2, radius=r, location=(k * 8 - 16 + random.random() * 4, random.random() * 8, random.random() * 4 + (r - 7) * .4))
w = bpy.data.worlds.new("ciel"); sc.world = w; w.use_nodes = True; wnt = w.node_tree
sky = wnt.nodes.new("ShaderNodeTexSky")
try: sky.sky_type = "NISHITA"
except Exception: pass
for k, v in (("sun_elevation", math.radians(38)), ("sun_rotation", math.radians(140)), ("altitude", 300), ("air_density", 1.2), ("dust_density", 1.4)):
    if hasattr(sky, k): setattr(sky, k, v)
bg = wnt.nodes["Background"]; bg.inputs["Strength"].default_value = 1.0
tco = wnt.nodes.new("ShaderNodeTexCoord"); sep = wnt.nodes.new("ShaderNodeSeparateXYZ"); wnt.links.new(tco.outputs["Generated"], sep.inputs[0])
ramp = wnt.nodes.new("ShaderNodeValToRGB"); E = ramp.color_ramp.elements
E[0].position = 0.0; E[0].color = (*hexc("D8ECF6"), 1); E[1].position = .28; E[1].color = (*hexc("3F8BE0"), 1)
mid = E.new(.04); mid.color = (*hexc("CFE6F7"), 1)
wnt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
mixw = wnt.nodes.new("ShaderNodeMixRGB"); mixw.inputs[2].default_value = (*hexc("CFE8FF"), 1)
wnt.links.new(ramp.outputs["Color"], mixw.inputs[1]); wnt.links.new(mixw.outputs[0], bg.inputs[0])
sun = bpy.data.lights.new("soleil", "SUN"); sun.energy = 3.6; sun.angle = math.radians(2.5)
so = bpy.data.objects.new("soleil", sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(52), 0, math.radians(140))

# ================= SOUFFLERIE (loin du décor, sous un dôme studio) =================
LAB = Vector((0, 0, -3000))
lab = empty("lab"); lab.location = LAB
for loc, en in (((-14, 18, 20), 6000), ((18, 14, 10), 3500), ((0, -20, 10), 2000)):
    L = bpy.data.lights.new("lum", "AREA"); L.energy = en; L.size = 14; lo = bpy.data.objects.new("lum", L); sc.collection.objects.link(lo); lo.parent = lab; lo.location = loc
    lo.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
# l'aile du labo : axe X = corde (l'air va de -X à +X), axe Y = envergure, Z = haut
SPAN = 9.0
wingme = bpy.data.meshes.new("aileLab"); aileL = obj(wingme, "aileLab", M["aileLab"], lab)
def build_wing(camber, thick, aoa):
    n = 50; up, lo = [], []
    for i in range(n + 1):
        x = i / n; yt = thick * 5 * (0.2969 * math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x ** 3 - 0.1015 * x ** 4) + .012
        yc = camber * ((2 * .4 * x - x * x) / .16 if x < .4 else ((1 - .8) + 2 * .4 * x - x * x) / .36)
        up.append((x * 6 - 3, (yc + yt) * 6)); lo.append((x * 6 - 3, (yc - yt) * 6))
    loop = up + lo[::-1][1:-1]
    ca, sa = math.cos(-aoa), math.sin(-aoa)
    rot = [(x * ca - z * sa, x * sa + z * ca) for x, z in loop]
    bm = bmesh.new(); A = [bm.verts.new((x, -SPAN / 2, z)) for x, z in rot]; B = [bm.verts.new((x, SPAN / 2, z)) for x, z in rot]; m = len(A)
    for i in range(m): bm.faces.new((A[i], A[(i + 1) % m], B[(i + 1) % m], B[i]))
    bm.faces.new(A[::-1]); bm.faces.new(B)
    bm.to_mesh(wingme); bm.free()
    for p in wingme.polygons: p.use_smooth = True
def streamY(x, y0, turn, aoa):
    yr = -x * math.sin(aoa); dy = y0 - yr; bump = math.exp(-(x * x) / 7) * .8 * math.tanh(dy / .45) * math.exp(-abs(dy) / 1.6)
    return y0 + bump - turn * ss((x + 3) / 6) * math.exp(-abs(y0) / 3.2)
NL, NP, YF = 11, 90, SPAN / 2 + .15  # filets juste devant l'extrémité visible de l'aile
lines = []
for k in range(NL):
    cu = bpy.data.curves.new("fil%d" % k, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .035; cu.bevel_resolution = 2
    sp = cu.splines.new("POLY"); sp.points.add(NP - 1); o = obj(cu, "fil%d" % k, M["filOr"] if k in (5, 6) else M["fil"], lab, False); lines.append((o, sp))
dots = [(prim("uv_sphere", "pt", M["point"], lab, segments=12, ring_count=8, radius=.11), k, d) for k in range(NL) for d in range(5)]
def arrow(name, m, length):
    a = empty(name, lab)
    s = prim("cylinder", name + "c", m, a, vertices=16, radius=.12, depth=length, location=(0, 0, length / 2))
    prim("cone", name + "t", m, a, vertices=20, radius1=.34, depth=.75, location=(0, 0, length + .37))
    return a
aUp, aDn, aW = arrow("haut", M["fleche"], 1.8), arrow("bas", M["flecheB"], 1.5), arrow("poids", M["flecheN"], 1.8)
aDn.rotation_euler.x = math.pi; aW.rotation_euler.x = math.pi
pH = prim("cube", "presH", M["presH"], lab, size=1, smooth=False); pH.scale = (6.4, SPAN, 1.4)
pB = prim("cube", "presB", M["presB"], lab, size=1, smooth=False); pB.scale = (6.4, SPAN, 1.2)
pH.location = (0, 0, 1.0); pB.location = (0, 0, -.9)

# ---------- fusion des objets statiques (rendu bien plus rapide) ----------
def join(objs, name):
    objs = [o for o in objs if o.type == "MESH"]
    if len(objs) < 2: return
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    for o in objs:
        if o.modifiers:
            bpy.context.view_layer.objects.active = o
            for md in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=md.name)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join(); objs[0].name = name
deco = [o for o in sc.objects if o.parent is None and o.type == "MESH" and o.name.split(".")[0] in ("tronc", "arbre", "axe", "bord", "seuil", "hangar", "toit", "tour", "vigie")]
join(deco, "decor")
nuages = [c for o in sc.objects if o.name.startswith("nuage") for c in o.children]
for o in nuages:
    mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
join(nuages, "nuages")
for root, parts in ((avion, AP), (voltige, VP)):
    keep = set(parts["gear"]) | {c for p in parts["flaps"] for c in p.children}
    fixed = [c for c in root.children if c.type == "MESH" and c not in keep]
    join(fixed, root.name + "_corps")

# ================= CAMÉRA =================
camd = bpy.data.cameras.new("cam"); camd.lens = 28; camd.dof.use_dof = True; camd.dof.aperture_fstop = 9
cam = bpy.data.objects.new("cam", camd); sc.collection.objects.link(cam); sc.camera = cam
target = empty("cible"); camd.dof.focus_object = target
tc = cam.constraints.new("TRACK_TO"); tc.target = target; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"

def hide(o, h):
    for c in [o] + list(o.children_recursive): c.hide_render = h

# ================= ÉTAT PAR INSTANT (temps « ancien », comme la version précédente) =================
last_wing = [None]
def state(t):
    inLab = 7.15 <= t < 56.3
    hide(lab, not inLab); hide(voltige, not (74.85 <= t < 80.9)); hide(avion, inLab or (74.85 <= t < 80.9))
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.9 if inLab else 1.0; mixw.inputs[0].default_value = 1.0 if inLab else 0.0
    so.hide_render = inLab
    for gpart in AP["gear"]: gpart.hide_render = inLab or t >= 72.5
    fl = seg(t, 65.0, 66.6) * (1 - seg(t, 74.0, 75.0))
    for p in AP["flaps"]: p.rotation_euler.x = .45 * fl; p.location.y = 1.9 + 1.9 * fl; p.location.z = -.85 - .3 * fl
    if inLab:
        if t < 18.45: camber, thick, aoa, turn = .045, .13, .05, .5
        else:
            aoa = .26 * seg(t, 25.4, 27.2); camber = .07 * seg(t, 35.4, 37.4); thick = lerp(.03, .12, seg(t, 35.4, 37.4))
            turn = 1.25 * seg(t, 27.2, 29.6) + 1.1 * seg(t, 37.0, 40.0)
        key = (round(camber, 3), round(thick, 3), round(aoa, 3))
        if key != last_wing[0]: build_wing(camber, thick, aoa); last_wing[0] = key
        myth = t < 18.45
        for k, (o, sp) in enumerate(lines):
            y0 = (k - 5) * .62; o.hide_render = myth and k not in (5, 6)
            for i in range(NP):
                x = -9 + 18 * i / (NP - 1); sp.points[i].co = (x, YF, streamY(x, y0, turn, aoa), 1)
        for m, k, d in dots:
            y0 = (k - 5) * .62
            if myth:
                if k not in (5, 6) or d: m.hide_render = True; continue
                m.hide_render = False; u = cl((t - 9.2) / 4.8); tr = cl((t - 14.6) / 3) if t > 14.4 else 0
                uu = tr * (1.35 if k == 5 else 1) if t > 14.4 else u; x = -6 + 12 * cl(uu)
                yy = .7 if k == 5 else -.7
            else:
                m.hide_render = False; x = -9 + ((t * 2.4 + d * 18 / 5 + k * .41) % 18); yy = y0
            m.location = (x, YF, streamY(x, yy, turn, aoa))
        up = seg(t, 32.2, 32.9) * (t < 50.4); dn = seg(t, 29.2, 30.0) * (t < 50.4); wt = seg(t, 51.8, 52.4)
        for a, v, loc in ((aUp, up * (1 + .35 * seg(t, 37.4, 40)), (-.2, YF, .9)), (aDn, dn, (5.2, YF, -.7)), (aW, wt * 1.3, (-.2, YF, -.6))):
            hide(a, v < .02); a.scale = (max(v, .02),) * 3; a.location = loc
        ph = seg(t, 41.6, 42.2) * (t < 50.4); pb = seg(t, 42.9, 43.5) * (t < 50.4)
        pH.hide_render = ph < .02; pB.hide_render = pb < .02; pH.scale.z = 1.4 * max(ph, .02); pB.scale.z = 1.2 * max(pb, .02)
        zc = (lerp(30, 26, seg(t, 7.2, 18.4)) if t < 18.45 else lerp(28, 24, seg(t, 19, 50)) + 3 * seg(t, 50.5, 55))
        cam.location = LAB + Vector((-6 + 2 * math.sin(t * .12), YF + zc, 4 + .6 * math.sin(t * .17)))
        target.location = LAB + Vector((.6, YF - 2, -.4)); camd.lens = 52; camd.dof.aperture_fstop = 22
        return
    camd.lens = 28; camd.dof.aperture_fstop = 9
    if t < 7.15:  # ouverture : en vol au-dessus des nuages
        u = t / 7.15; avion.location = (0, 60 - 55 * u, 240); avion.rotation_euler = (0, math.sin(t * .6) * .05, 0)
        cam.location = avion.location + Vector((lerp(-44, -30, ss(u)), lerp(-58, -40, ss(u)), lerp(14, 6, u))); target.location = avion.location + Vector((0, -4, 0))
    elif t < 74.85:  # piste : accélération, volets, décollage
        run = cl((t - 56.4) / 14.2); y = 150 - 260 * run * run; climb = cl((t - 69.5) / 6)
        z = 3.9 + 40 * climb * climb; avion.location = (0, y - 120 * climb, z); avion.rotation_euler = (.18 * ss((t - 68.8) / 1.2) * (1 - .4 * climb), 0, 0)
        fz = seg(t, 62.9, 64.2) * (1 - seg(t, 69.6, 70.6)); u = seg(t, 56.3, 74.8)
        off = Vector((lerp(lerp(-26, -40, u), -22, fz), lerp(lerp(-50, -30, u), -4, fz), lerp(lerp(1.5, 8, u), 5, fz)))
        cam.location = avion.location + off; target.location = avion.location + Vector((lerp(0, -9, fz), lerp(-6, 3, fz), lerp(1.5, -1, fz)))
    elif t < 80.9:  # voltige sur le dos
        u = (t - 74.85) / 6.05; voltige.location = (lerp(-50, 50, u), 0, 240 + math.sin(u * 3) * 3)
        voltige.rotation_euler = (0, math.pi * ss((u - .15) / .3), -math.pi / 2)
        cam.location = Vector((0, -38, 246)); target.location = voltige.location
    else:  # fin : l'avion s'éloigne
        u = cl((t - 80.9) / 8); avion.location = (0, -20 - 110 * u, 240 + 12 * u); avion.rotation_euler = (-.05, math.sin(t) * .04, 0)
        cam.location = Vector((-24 + 8 * u, 40, 238)); target.location = avion.location + Vector((0, -2, 2))

def on_frame(scene, depsgraph=None):
    state(to_old(scene.frame_current / FPS))
bpy.app.handlers.frame_change_pre.clear(); bpy.app.handlers.frame_change_pre.append(on_frame)
sc.render.image_settings.file_format = "PNG"
if "--anim" in args:
    sc.frame_start = int(arg("--from", 0)); sc.frame_end = int(arg("--to", sc.frame_end))
    sc.render.filepath = OUT + "film/"; bpy.ops.render.render(animation=True)
else:
    for fr in [int(x) for x in arg("--images", "30").split(",")]:
        sc.frame_set(fr); sc.render.filepath = OUT + "f_%04d" % fr; bpy.ops.render.render(write_still=True)
