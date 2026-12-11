# Cabeza del busto esculpida por volúmenes (skill scenario-blender-sculpting), sobre el torso actual.
# Parte del busto que genera tools/blender/busto-desde-fotos.py (correr ese primero: este reemplaza su cabeza).
# Uso: blender -b blender/busto.blend --factory-startup --python-exit-code 1 --python tools/blender/busto-esculpido.py -- <carpeta de renders>
#
# Método (estructura primero, superficie al final): campo de distancia "Clay" con masas y planos
# declarados (cráneo con lados planos, bloque de mandíbula con ángulo goníaco, mentón, pómulos,
# arcos superciliares, nariz, cuencas con párpados, orejas, cuello inclinado), luego remallado y
# líneas secundarias (boca, labio inferior, fosas nasales). La receta base es la de la skill
# (cabeza de ejemplo en fracciones de H), ajustada a lo medido en las fotos de busto/:
# perfil de nariz, labios y mentón, oreja y profundidad del cráneo.
# El pelo es una pieza aparte, con borde por azimut y mechones peinados hacia atrás.
# Sin fotos como textura: el material es el bronce procedural del .blend.
import bpy, bmesh, math, os, sys
import numpy as np

SKILLS = os.path.join(os.path.expanduser('~'), '.claude', 'skills')
sys.path += [os.path.join(SKILLS, 'scenario-blender-sculpting', 'scripts'), os.path.join(SKILLS, 'scenario-blender-expert', 'scripts')]
import bx_sculpt as S

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SALIDA = os.path.join(RAIZ, 'blender')
RENDERS = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else os.path.join(SALIDA, 'renders')
os.makedirs(RENDERS, exist_ok=True)

# ---------- Tabla de diseño (P1) ----------
ALTO = 0.64            # busto completo, tamaño natural
Z_MENTON = 0.408       # medido en la foto de perfil
H = 0.232              # cabeza: mentón a coronilla (0,408 → 0,64)
SY, Y0 = 0.867, -0.0446  # profundidad: la receta (fracciones de H) se ajusta a frente y nuca medidas
def h(x, y, z):         # receta de la skill → mundo (m)
    return (x * H, Y0 + y * H * SY, Z_MENTON + z * H)
def hr(rx, ry, rz):
    return (rx * H, ry * H * SY, rz * H)
FRONT, SIDE, BELOW = (0, 1, 0), (-1, 0, 0), (0, 0, 1)
STYLE = {'eye_r': 0.0125, 'lid_t': 0.0026}   # realista: globo ocular de 24 mm
CUES = ['pelo corto peinado hacia atrás con volumen arriba', 'cuello de camisa con solapas (del torso)']

# ---------- Torso actual: se conserva bajo el cuello ----------
cuerpo = bpy.data.objects['Busto']
for m in list(cuerpo.modifiers): cuerpo.modifiers.remove(m)
Z_CORTE = 0.402
bm = bmesh.new(); bm.from_mesh(cuerpo.data)
quitar = [v for v in bm.verts if v.co.z > Z_CORTE]
anillo = np.array([(v.co.x, v.co.y) for v in bm.verts if Z_CORTE - 0.012 < v.co.z <= Z_CORTE])
bmesh.ops.delete(bm, geom=quitar, context='VERTS')
# Se tapa el hueco: el cuello nuevo sale de esa tapa, dentro del cuello de la camisa
bordes = [e for e in bm.edges if e.is_boundary]
bmesh.ops.holes_fill(bm, edges=bordes, sides=0)
bm.to_mesh(cuerpo.data); bm.free()
cuerpo.name = 'Busto_cuerpo'
cx, cy = 0.0, float((anillo[:, 1].max() + anillo[:, 1].min()) / 2)
r_hueco = float(np.max(np.hypot(anillo[:, 0] - cx, anillo[:, 1] - cy)))
print('hueco del cuello: centro y', round(cy, 4), 'radio', round(r_hueco, 4))

# ---------- Blockout + formas primarias (P2, P5) ----------
VOX = H / 110
clay = S.Clay((-0.11, -0.17, 0.30), (0.11, 0.10, 0.665), VOX)

def craneo():
    c = S.sd_ellipsoid(h(0, 0.07, 0.60), hr(0.335, 0.43, 0.43))
    for s in (1, -1):   # lados del cráneo planos y frente que se estrecha desde arriba
        c = c.clip(S.sd_halfspace(h(0.312 * s, 0, 0), (s, 0, 0)), 0.10 * H)
        c = c.clip(S.sd_halfspace(h(0.25 * s, -0.22, 0), (s, -0.55, 0)), 0.12 * H)
    return c
clay.add(craneo())
clay.add(S.sd_round_box(h(0, -0.215, 0.50), hr(0.25, 0.085, 0.10), 0.06 * H), blend=0.09 * H)   # plano frontal de los ojos
# Mandíbula: bloque DETRÁS del montículo de la boca, ángulo goníaco bajo la oreja (medido)
gon = (0.060, -0.012, 0.440)
jaw = S.sd_round_box((0, -0.055, 0.447), (0.064, 0.045, 0.030), 0.06 * H, rot=(-6, 0, 0))
for s in (1, -1):
    g = (gon[0] * s, gon[1], gon[2])
    jaw = jaw.clip(S.sd_halfspace(g, (0.92 * s, -0.36, -0.14)), 0.05 * H)   # lado: se afina hacia el mentón
    jaw = jaw.clip(S.sd_halfspace(g, (0.28 * s, 0.33, -0.90)), 0.03 * H)    # línea de la mandíbula
jaw = jaw.clip(S.sd_halfspace((0, -0.115, 0.408), (0, 0.34, -0.94)), 0.025 * H)   # cara inferior
jaw = jaw.clip(S.sd_halfspace((0, 0.0, 0.438), (0, 0.97, -0.24)), 0.025 * H)      # rama: esquina goníaca
clay.add(jaw, blend=0.15 * H)
clay.add(S.sd_round_box((0, -0.108, 0.422), (0.018, 0.013, 0.013), 0.010), blend=0.14 * H)   # mentón cuadrado (perfil: −0,123)
clay.add(S.sd_ellipsoid((0, -0.107, 0.455), (0.033, 0.020, 0.020)), blend=0.06 * H)          # montículo de la boca (labios −0,129)
zyg = S.sd_ellipsoid(h(0.235, -0.14, 0.415), hr(0.055, 0.14, 0.05), rot=(0, 0, -23))          # pómulo: de la oreja a la mejilla
zyg = zyg.clip(S.sd_halfspace(h(0.235, -0.14, 0.395), (0.30, -0.30, -0.90)), 0.02 * H)       # su plano inferior
clay.add(zyg, blend=0.10 * H, mirror=True)
clay.add(S.sd_ellipsoid((0.026, -0.111, 0.551), (0.020, 0.007, 0.006), rot=(0, 0, 8)), blend=0.08 * H, mirror=True)   # arcos superciliares, suaves
clay.add(S.sd_sphere((0, -0.113, 0.545), 0.007), blend=0.06 * H)                                      # glabela
# Nariz del perfil medido: entrecejo (−0,122; 0,537) → punta (−0,148; 0,491), base 0,478
clay.add(S.sd_cone((0, -0.117, 0.540), (0, -0.134, 0.496), 0.0065, 0.0095), blend=0.04 * H)
clay.add(S.sd_sphere((0, -0.137, 0.491), 0.0105), blend=0.02 * H)                                     # punta
clay.add(S.sd_sphere((0.0135, -0.124, 0.483), 0.0085), blend=0.05 * H, mirror=True)                  # aletas, metidas
# Ojos: cuenca 1,1 × el globo, párpados como cáscaras delgadas, globo dentro (todo en bronce)
er, t = STYLE['eye_r'], STYLE['lid_t']
c_ojo = np.array((0.0325, -0.100, 0.526))
def parpado(c, r, arriba):
    a = math.radians(30 if arriba else 32)   # ojos abiertos (21° se leía dormido en este rostro)
    n = (0, -math.sin(a), -math.cos(a)) if arriba else (0, -math.sin(a), math.cos(a))
    cap = S.sd_sphere(tuple(c), r + t).cut(S.sd_sphere(tuple(c), r * 0.98))
    cap = cap.clip(S.sd_halfspace(tuple(c), n))
    return cap.clip(S.sd_halfspace(tuple(c), (0, 1, 0)))   # solo delante del centro: sin bolsillo sellado
clay.sub(S.sd_sphere(tuple(c_ojo), er * 1.1), blend=0.03 * H, mirror=True)
clay.add(S.sd_sphere(tuple(c_ojo), er), blend=0.004, mirror=True)
clay.add(parpado(c_ojo, er, True), blend=0.012 * H, mirror=True)
clay.add(parpado(c_ojo, er, False), blend=0.012 * H, mirror=True)
# Orejas (posición medida en el perfil: centro y +0,0105, z 0,506) con la concha hundida
oreja = S.sd_ellipsoid((0.074, 0.0105, 0.506), (0.0093, 0.017, 0.0336), rot=(-14, 14, 6))
oreja = oreja.cut(S.sd_ellipsoid((0.081, 0.009, 0.507), (0.007, 0.0116, 0.0243), rot=(-14, 14, 6)), 0.01 * H)
clay.add(oreja, blend=0.02 * H, mirror=True)
# Cuello inclinado hacia delante (garganta −0,05, nuca +0,035 a z 0,41), metido en el hueco del torso
clay.add(S.sd_cone((0, cy, 0.36), (0, -0.022, 0.455), 0.056, 0.043), blend=0.03 * H)   # cuello real ≈ 5 cm de radio
clay.add(S.sd_cone((0, cy, 0.37), (0, -0.008, 0.412), r_hueco - 0.002, 0.05), blend=0.03 * H)   # base del cuello: tapa el hueco del torso
clay.intersect(S.sd_halfspace((0, 0, 0.385), (0, 0, -1)))
cabeza = clay.to_object('Busto_cabeza')

# ---------- Secundarias (P3, P6): remallado y líneas ----------
rep = S.remesh_stage(cabeza, H / 150, relax=2)
sc = S.Sculptor(cabeza, symmetry_x=True, front_faces_only=True)
def frente(x, z): return (x, -1.0, z)
mz = 0.454
sc.crease_line([frente(0, mz), frente(0.008, mz + .0005), frente(0.016, mz + .0012), frente(0.022, mz + .002)],
               0.004, 0.0018, pinch=0.5, project=FRONT)                                  # boca, neutra
sc.crease_line([frente(0, mz + .009), frente(0.010, mz + .0085), frente(0.019, mz + .006)],
               0.0035, -0.0006, pinch=0.6, project=FRONT)                                # borde del labio superior
sc.crease_line([frente(0, 0.436), frente(0.010, 0.437), frente(0.018, 0.440)],
               0.006, 0.0022, pinch=0.3, project=FRONT)                                  # surco bajo el labio: entrante del mentón
sc.dab('draw', sc.on_surface((0.009, -0.134, 0.466), BELOW), 0.004, strength=-1.0, height=-0.0025)   # rayo desde bajo la nariz, no desde el mentón   # fosas nasales
sc.commit()

# ---------- Pelo: pieza aparte (P16) ----------
crane = craneo()
yc = Y0 + 0.07 * H * SY
def nacimiento(az):   # altura del borde del pelo según el azimut (0 = frente): frente, sien, sobre la oreja, nuca
    return np.interp(np.abs(az), [0, 0.7, 1.15, 1.6, 2.2, math.pi], [0.588, 0.578, 0.545, 0.538, 0.48, 0.445])
def grosor(z, hl): return 0.0008 + 0.007 * np.clip((z - hl) / 0.05, 0, 1)   # a ras de la piel en el borde: sin escalón de casco
clay_p = S.Clay((-0.10, -0.15, 0.42), (0.10, 0.09, 0.675), H / 110)
masa = S.Prim(lambda x, y, z: crane(x, y, z) - grosor(z, nacimiento(np.arctan2(x, -(y - yc)))), np.array((-0.10, -0.15, 0.42)), np.array((0.10, 0.09, 0.675)))
borde = S.Prim(lambda x, y, z: nacimiento(np.arctan2(x, -(y - yc))) - z, np.array((-1, -1, -1.0)), np.array((1, 1, 2.0)))
clay_p.add(masa.clip(borde, 0.006))
# Mechones peinados hacia atrás: guías sobre el cráneo desde el borde del pelo hasta la nuca
def cuero(az, el, off=0.002):
    # punto del cráneo (elipsoide) en azimut az y elevación el, empujado `off` hacia fuera
    cxe, rad = np.array(h(0, 0.07, 0.60)), np.array(hr(0.335, 0.43, 0.43))
    d = np.array((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    return cxe + d * rad * (1 + off / rad.mean())
for k, az0 in enumerate([-0.75, -0.38, 0.0, 0.36, 0.72]):   # pocos mechones anchos: surcos, no costillas
    # delante: azimut az0 subiendo de 25° a 85°; detrás: azimut π − az0 (mismo lado) bajando a 25°
    guia = [cuero(az0, math.radians(30 + 45 * f)) for f in np.linspace(0, 1, 6)]   # nace detrás del borde; no llega a la coronilla
    guia += [cuero(math.pi - az0 * 0.8, math.radians(78 - 53 * f)) for f in np.linspace(0.15, 1, 5)]
    r = [0.006, 0.014, 0.018, 0.018, 0.017, 0.016, 0.015, 0.014, 0.012, 0.009, 0.006]   # fino al nacer, ancho y plano arriba
    clay_p.stroke(guia, r, [0.001, 0.0025, 0.003, 0.0022, 0.0012, 0.0008, 0.0012, 0.0014, 0.0012, 0.001, 0.0008], op='add', blend=0.008)
pelo = clay_p.to_object('Busto_pelo', symmetric=False)
S.remesh_stage(pelo, H / 150, relax=1, symmetric=False)

# ---------- Informe de etapa ----------
print('cabeza', S.stage_report(cabeza, H / 150))
try:
    print('cara inferior', {k: v for k, v in S.lower_face_report(cabeza, H, chin_z=Z_MENTON).items() if k == 'ball'})
except Exception as e:
    print('lower_face_report no disponible:', e)
for nombre, d in (('frente', (0, -1, 0.05)), ('tres_cuartos', (-0.75, -1.0, 0.12)), ('perfil', (-1, 0, 0.02))):
    S.final_render([cabeza, pelo], os.path.join(RENDERS, f'cabeza_{nombre}.png'), direction=d, lens=90, res=900)
print('LISTO_ESCULPIDO')
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDERS, 'busto-esculpido-etapa.blend'), copy=True)

# ---------- Ensamblado: cabeza + pelo + torso en un solo objeto ----------
for o in bpy.data.objects: o.select_set(False)
for o in (cuerpo, cabeza, pelo): o.select_set(True)
bpy.context.view_layer.objects.active = cuerpo
bpy.ops.object.join()
busto = cuerpo; busto.name = 'Busto'
busto.data.materials.clear()
mat = bpy.data.materials['Bronce_patina']
busto.data.materials.append(mat)
for p in busto.data.polygons: p.material_index = 0
busto.data.shade_smooth()
# UV nuevas para hornear (las del torso no cubren la cabeza)
while busto.data.uv_layers: busto.data.uv_layers.remove(busto.data.uv_layers[0])
busto.data.uv_layers.new(name='UVMap')
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003)
bpy.ops.object.mode_set(mode='OBJECT')

# ---------- Horneado del bronce procedural para el visor ----------
nt = mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
color = bsdf.inputs['Base Color'].links[0].from_socket
for n in [n for n in nt.nodes if n.type == 'TEX_IMAGE']: nt.nodes.remove(n)
esc = bpy.context.scene
esc.render.engine = 'CYCLES'; esc.cycles.samples = 16; esc.cycles.device = 'CPU'
img = bpy.data.images.get('Bronce_horneado') or bpy.data.images.new('Bronce_horneado', 2048, 2048)
img.scale(2048, 2048)
tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img
emis = nt.nodes.new('ShaderNodeEmission')
salida = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
nt.links.new(color, emis.inputs['Color']); nt.links.new(emis.outputs['Emission'], salida.inputs['Surface'])
nt.nodes.active = tex
bpy.ops.object.bake(type='EMIT', margin=8, use_clear=True)
nt.links.new(bsdf.outputs['BSDF'], salida.inputs['Surface']); nt.nodes.remove(emis); nt.nodes.remove(tex)
img.filepath_raw = os.path.join(SALIDA, 'busto-bronce.jpg'); img.file_format = 'JPEG'; img.save()

# Reducción para el visor (el .blend guarda la malla completa, sin aplicar)
dec = busto.modifiers.new('Reducir_para_visor', 'DECIMATE')
tris = sum(len(p.vertices) - 2 for p in busto.data.polygons)
dec.ratio = min(1.0, 40000 / tris)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SALIDA, 'busto.blend'))

mglb = bpy.data.materials.get('Bronce_patina_visor') or bpy.data.materials.new('Bronce_patina_visor')
if not mglb.node_tree: mglb.use_nodes = True
b2 = next(n for n in mglb.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
t2 = next((n for n in mglb.node_tree.nodes if n.type == 'TEX_IMAGE'), None) or mglb.node_tree.nodes.new('ShaderNodeTexImage')
t2.image = img
mglb.node_tree.links.new(t2.outputs['Color'], b2.inputs['Base Color'])
b2.inputs['Metallic'].default_value = 0.6; b2.inputs['Roughness'].default_value = 0.42
busto.data.materials[0] = mglb
bpy.ops.export_scene.gltf(filepath=os.path.join(SALIDA, 'busto.glb'), export_format='GLB', use_selection=False,
    export_yup=True, export_apply=True, export_texcoords=True, export_normals=True,
    export_animations=False, export_draco_mesh_compression_enable=False)
busto.data.materials[0] = mat
dg = bpy.context.evaluated_depsgraph_get()
print('LISTO_BUSTO', tris, 'triángulos en el .blend;', sum(len(p.vertices) - 2 for p in busto.evaluated_get(dg).data.polygons), 'en el GLB')
