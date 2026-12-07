# Realismo de la sala (D-46, D-47): texturas PBR en los materiales y luz horneada.
# Uso: blender -b "blender/Museo cupulas.blend" --factory-startup --python-exit-code 1 \
#        --python tools/blender/materiales-y-luz.py -- [lado_px] [muestras]
# Hace, sobre la sala abierta:
#   1. Texturas de Poly Haven (blender/texturas/, CC0) en los materiales de la arquitectura,
#      con UV de proyección cúbica a escala real (TEXCOORD_0).
#   2. Un segundo juego de UV, "Luz" (TEXCOORD_1), empaquetado para toda la arquitectura interior.
#   3. Horneado con Cycles de la luz (directa + rebotes, sin color de superficie) en una sola imagen.
#   4. Guarda viewer/assets/models/sala-luz.webp (sRGB) y sala-luz.json (intensidad) y el .blend.
#   5. Exporta blender/sala-export.glb para `npm run tools:optimizar`.
import bpy, bmesh, json, math, os, sys, time
import numpy as np

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
TEX = os.path.join(RAIZ, 'blender', 'texturas')
DERIV = os.path.join(TEX, '_derivadas')
MODELOS = os.path.join(RAIZ, 'viewer', 'assets', 'models')
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
LADO = int(args[0]) if len(args) > 0 else 4096
MUESTRAS = int(args[1]) if len(args) > 1 else 96
os.makedirs(DERIV, exist_ok=True)

# ---------- 1. Materiales ----------
# material: (textura, tamaño real en m, color de destino o None para el color de la foto, fuerza del relieve)
# Los colores de destino conservan el diseño aprobado (muro gris medio D-52, estuco crema, banca negra):
# de la foto se toma solo la variación de tono, no el color.
MATERIALES = {
    'Muro_interior_gris':  ('painted_plaster_wall', 2.0, (0.25, 0.25, 0.255), 1.0),   # gris medio ≈ #8a8a8a (D-52; antes 0,06 de D-44)
    'Piso_baldosa_barro':  ('terracotta_floor_tiles', 2.08, None, 1.0),
    'Cielo_blanco':        ('white_plaster_02', 1.0, (0.85, 0.84, 0.80), 0.5),
    'Estuco_crema':        ('white_stucco', 2.0, (0.78, 0.60, 0.34), 0.8),
    'Banca_negra':         ('smoked_walnut_veneer', 1.0, (0.035, 0.025, 0.02), 0.5),
}

def cargar(ruta, no_color):
    im = bpy.data.images.load(ruta, check_existing=True)
    if no_color: im.colorspace_settings.name = 'Non-Color'
    return im

def color_teñido(textura, destino):
    """Imagen nueva: la variación de luminancia de la foto alrededor del color de destino."""
    nombre = f'{textura}_tenido.jpg'
    ruta = os.path.join(DERIV, nombre)
    src = bpy.data.images.load(os.path.join(TEX, textura, f'{textura}_color_1k.jpg'))
    w, h = src.size
    px = np.empty(w * h * 4, np.float32); src.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    lum = 0.2126 * px[..., 0] + 0.7152 * px[..., 1] + 0.0722 * px[..., 2]
    var = np.clip(lum / max(lum.mean(), 1e-4), 0.6, 1.4)   # ±40 % de variación como máximo
    # destino está en lineal; los píxeles de una imagen sRGB en Blender también son lineales
    out = np.empty_like(px); out[..., 3] = 1
    for c in range(3): out[..., c] = np.clip(destino[c] * var, 0, 1)
    dst = bpy.data.images.new(nombre, w, h); dst.pixels.foreach_set(out.ravel())
    dst.filepath_raw = ruta; dst.file_format = 'JPEG'; dst.save()
    bpy.data.images.remove(src); bpy.data.images.remove(dst)
    return bpy.data.images.load(ruta)

def armar_material(mat, textura, destino, fuerza):
    nt = mat.node_tree
    for n in list(nt.nodes):
        if n.type not in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL'): nt.nodes.remove(n)
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = 'UVMap'
    col = nt.nodes.new('ShaderNodeTexImage')
    col.image = color_teñido(textura, destino) if destino else cargar(os.path.join(TEX, textura, f'{textura}_color_1k.jpg'), False)
    nor = nt.nodes.new('ShaderNodeTexImage'); nor.image = cargar(os.path.join(TEX, textura, f'{textura}_normal_1k.jpg'), True)
    rug = nt.nodes.new('ShaderNodeTexImage'); rug.image = cargar(os.path.join(TEX, textura, f'{textura}_rugosidad_1k.jpg'), True)
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = fuerza
    for t in (col, nor, rug): nt.links.new(uv.outputs['UV'], t.inputs['Vector'])
    nt.links.new(col.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(rug.outputs['Color'], bsdf.inputs['Roughness'])
    nt.links.new(nor.outputs['Color'], nmap.inputs['Color'])
    nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
    bsdf.inputs['Metallic'].default_value = 0.0

for nombre, (textura, _, destino, fuerza) in MATERIALES.items():
    armar_material(bpy.data.materials[nombre], textura, destino, fuerza)
rm = next(n for n in bpy.data.materials['Riel_metal'].node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
rm.inputs['Metallic'].default_value = 0.9; rm.inputs['Roughness'].default_value = 0.35
print('materiales listos')

# ---------- 2. UV a escala real (proyección cúbica en coordenadas de mundo) ----------
def mat_de(o):
    return o.material_slots[0].material.name if o.material_slots and o.material_slots[0].material else None

visibles = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.visible_get()]
for o in visibles:
    m = mat_de(o)
    if m not in MATERIALES: continue
    tam = MATERIALES[m][1]
    me = o.data
    if not me.uv_layers: me.uv_layers.new(name='UVMap')
    me.uv_layers[0].name = 'UVMap'
    bm = bmesh.new(); bm.from_mesh(me)
    capa = bm.loops.layers.uv[me.uv_layers[0].name]
    mw = o.matrix_world; nm = mw.to_3x3().inverted().transposed()
    for f in bm.faces:
        n = (nm @ f.normal); ax = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            p = mw @ lp.vert.co
            u, v = [(p.y, p.z), (p.x, p.z), (p.x, p.y)][ax]
            lp[capa].uv = (u / tam, v / tam)
    bm.to_mesh(me); bm.free()
print('UV a escala listas')

# ---------- 3. Segundo juego de UV para la luz ----------
# Solo arquitectura interior que recibe luz horneada. Fuera: colisiones (COL_), metal pequeño
# (rieles y focos), exterior y tragaluces (transparentes), que siguen con la luz de respaldo.
SIN_LUZ = {'Riel_metal', 'Tragaluz_translucido', 'Estuco_crema', 'Cubierta_facetada', 'Ladrillo_plaza'}
con_luz = [o for o in visibles if not o.name.startswith('COL_') and mat_de(o) and mat_de(o) not in SIN_LUZ]
for o in con_luz:
    me = o.data
    if me.users > 1: o.data = me.copy(); me = o.data   # datos compartidos: cada objeto necesita su propia zona de luz
    if not me.uv_layers: me.uv_layers.new(name='UVMap')   # TEXCOORD_0 debe existir antes que la de luz
    if 'Luz' not in me.uv_layers: me.uv_layers.new(name='Luz')
    me.uv_layers.active = me.uv_layers['Luz']
bpy.ops.object.select_all(action='DESELECT')
for o in con_luz: o.select_set(True)
bpy.context.view_layer.objects.active = con_luz[0]
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, scale_to_bounds=False)
bpy.ops.uv.pack_islands(margin=3.0 / LADO, rotate=True, margin_method='FRACTION')
bpy.ops.object.mode_set(mode='OBJECT')
print('UV de luz listas:', len(con_luz), 'objetos')

# ---------- 4. Horneado ----------
esc = bpy.context.scene
esc.render.engine = 'CYCLES'
esc.cycles.device = 'CPU'; esc.cycles.samples = MUESTRAS
esc.render.bake.use_pass_direct = True; esc.render.bake.use_pass_indirect = True
esc.render.bake.use_pass_color = False
esc.render.bake.margin = 6; esc.render.bake.margin_type = 'EXTEND'
luz = bpy.data.images.new('Sala_luz', LADO, LADO, float_buffer=True)
nodos_bake = []
for m in {mat_de(o) for o in con_luz}:
    nt = bpy.data.materials[m].node_tree
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = luz
    uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'Luz'; nt.links.new(uvn.outputs['UV'], t.inputs['Vector'])
    for n in nt.nodes: n.select = False
    t.select = True; nt.nodes.active = t; nodos_bake.append((nt, t, uvn))
t0 = time.time()
bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, use_clear=True, margin=6)
print(f'horneado en {time.time() - t0:.0f} s')
for nt, t, uvn in nodos_bake: nt.nodes.remove(t); nt.nodes.remove(uvn)
for o in con_luz: o.data.uv_layers.active = o.data.uv_layers[0]; o.data.uv_layers[0].active_render = True   # el juego 0 (texturas) sigue siendo TEXCOORD_0

# ---------- 5. Imagen de luz para el visor ----------
px = np.empty(LADO * LADO * 4, np.float32); luz.pixels.foreach_get(px); px = px.reshape(LADO, LADO, 4)
rgb = px[..., :3]
usados = rgb.max(axis=2) > 1e-5
k = float(np.percentile(rgb.max(axis=2)[usados], 99.7)) if usados.any() else 1.0
# Suavizado dentro de cada zona (sin mezclar con el fondo vacío): quita el ruido del horneado rápido
def _gauss(img, sigma):
    r = int(3 * sigma); x = np.arange(-r, r + 1); k1 = np.exp(-0.5 * (x / sigma) ** 2); k1 /= k1.sum()
    for eje in (0, 1):
        img = np.apply_along_axis(lambda v: np.convolve(v, k1, 'same'), eje, img)
    return img
SIGMA = max(1.0, LADO / 700)
m = usados.astype(np.float32)
den = _gauss(m, SIGMA)
for c in range(3):
    rgb[..., c] = np.where(usados, _gauss(rgb[..., c] * m, SIGMA) / np.maximum(den, 1e-4), 0)
norm = np.clip(rgb / k, 0, 1)
srgb = np.where(norm <= 0.0031308, norm * 12.92, 1.055 * np.power(norm, 1 / 2.4) - 0.055)   # más precisión en las sombras
out = np.ones((LADO, LADO, 4), np.float32); out[..., :3] = srgb
img = bpy.data.images.new('sala-luz', LADO, LADO)   # imagen de 8 bits: se guarda tal cual
img.colorspace_settings.name = 'Non-Color'
img.pixels.foreach_set(out.ravel())
img.filepath_raw = os.path.join(MODELOS, 'sala-luz.webp'); img.file_format = 'WEBP'
esc.render.image_settings.quality = 90
img.save()
# Cycles hornea la irradiancia ya dividida por π respecto de three.js (BRDF de Lambert): se compensa en el visor.
json.dump({'archivo': 'sala-luz.webp', 'intensidad': round(k, 4), 'canal_uv': 1,
           'nota': 'Generado por tools/blender/materiales-y-luz.py (D-46). Intensidad = valor lineal que corresponde al blanco de la imagen.'},
          open(os.path.join(MODELOS, 'sala-luz.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('luz guardada, intensidad', round(k, 4))

# ---------- 6. Guardar y exportar ----------
esc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else esc.render.engine
bpy.ops.wm.save_mainfile()
bpy.ops.export_scene.gltf(filepath=os.path.join(RAIZ, 'blender', 'sala-export.glb'), export_format='GLB', use_visible=True,
    export_lights=False, export_cameras=False, export_yup=True, export_apply=True,
    export_texcoords=True, export_normals=True, export_tangents=False,
    export_animations=False, export_draco_mesh_compression_enable=False, export_image_format='AUTO')
print('LISTO_SALA')
