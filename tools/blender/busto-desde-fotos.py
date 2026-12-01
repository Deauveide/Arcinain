# Busto 3D a partir de 4 fotos (frente, perfil derecho, perfil izquierdo, espalda).
# Uso: blender -b --python tools/blender/busto-desde-fotos.py
# Sin generador de IA: la forma sale de contornos medidos a mano en cada foto (ancho en
# frente/espalda, profundidad en perfil) y el rostro, de puntos medidos en recortes ampliados
# (perfil: ceja, nariz, labios, mentón; frente: ojos, nariz, boca). Las fotos NO se usan como
# textura (traían fondo): el color es un material procedural de bronce, horneado para el visor.
import bpy, bmesh, numpy as np, math, os

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
FOTOS = os.path.join(RAIZ, 'busto')
SALIDA = os.path.join(RAIZ, 'blender')
# Busto de tamaño natural: 64 cm de alto con base; la cabeza (coronilla a mentón) mide ≈ 22,5 cm.
H = 0.64

# Contornos medidos en px sobre la foto reducida a 768 px de ancho.
FRONT = [(0,330,360),(10,280,410),(50,225,455),(100,205,470),(150,205,475),(200,215,480),(250,225,465),(300,260,440),(350,285,420),(380,285,445),(400,250,470),(425,220,500),(450,160,560),(500,90,600),(550,60,630),(600,45,635),(650,40,620),(700,55,580),(725,250,560),(760,275,555),(800,255,560),(850,215,575),(900,200,585),(930,215,560)]  # (y, izq, der)
BACK = [(40,370,440),(50,340,470),(100,305,505),(150,295,515),(200,290,520),(250,305,500),(300,320,475),(350,330,470),(380,300,485),(400,285,500),(425,270,550),(450,180,600),(500,110,665),(550,90,700),(600,85,710),(650,95,700),(700,150,630),(730,245,520),(760,265,510),(800,240,545),(850,205,595),(900,200,600),(915,230,560)]
SIDE2 = [(30,410,450),(50,330,480),(100,300,530),(150,290,550),(200,290,560),(250,295,598),(300,305,560),(350,315,560),(375,325,545),(400,300,460),(425,290,450),(450,275,445),(500,255,455),(550,240,470),(600,230,480),(650,228,488),(700,232,485),(750,245,470),(800,255,495),(850,262,495),(900,258,490),(950,260,488),(1015,262,485)]  # (y, atrás, frente); mira a la derecha
SIDE3 = [(75,330,390),(80,300,420),(150,250,470),(250,215,470),(350,245,440),(400,280,470),(450,340,490),(550,320,590),(650,310,605),(750,315,560),(850,310,550),(950,320,545),(1000,330,540)]  # (y, frente, atrás); mira a la izquierda

# Perfil del rostro (foto de perfil, recorte ampliado): (y, x del borde delantero)
ROSTRO = [(135,550),(155,561),(175,570),(195,564),(230,582),(250,594),(265,602),(275,592),(285,570),(307,573),(322,567),(335,569),(352,560),(372,564),(392,552)]
# Frente "liso" de la cara (sin nariz, labios ni mentón): base sobre la que va el relieve
LISO = [(135,548),(175,562),(260,565),(320,558),(372,556),(392,548)]

def tabla(T, y0, alto):
    T = sorted(T, key=lambda r: -r[0])
    t = np.array([(y0 - r[0]) / alto for r in T])
    a = np.array([r[1] for r in T], float); b = np.array([r[2] for r in T], float)
    return t, a, b

def interp(tab, tt):
    t, a, b = tab
    return np.interp(tt, t, a), np.interp(tt, t, b)

def tperfil(y): return (1015 - y) / 977   # altura relativa en la foto de perfil (la de referencia)

VISTAS = {
    'frente':  ('IMG_20261123_195452.jpg', tabla(FRONT, 930, 922)),
    'perfil_d': ('IMG_20261123_195503.jpg', tabla(SIDE2, 1015, 977)),
    'perfil_i': ('IMG_20261123_195510.jpg', tabla(SIDE3, 1000, 920)),
    'espalda': ('IMG_20261123_195519.jpg', tabla(BACK, 915, 870)),
}
Y0 = {'frente': (930, 922), 'perfil_d': (1015, 977), 'perfil_i': (1000, 920), 'espalda': (915, 870)}

# La foto de frente se tomó desde arriba: sus rasgos caen más bajos que en el perfil.
# Correspondencia de alturas (perfil → frente) por puntos: mentón, boca, nariz, ojos, ceja.
T_PERFIL = [0, 0.45, 0.638, 0.709, 0.768, 0.822, 0.860, 1]
T_FRENTE = [0, 0.45, 0.607, 0.678, 0.754, 0.816, 0.851, 1]
def t_frente(t): return float(np.interp(t, T_PERFIL, T_FRENTE))

# Rasgos (altura en t del perfil; posición lateral u = x / medio ancho de la cabeza)
T_OJO, T_CEJA, T_NARIZ, T_BOCA = 0.822, 0.857, 0.772, 0.709
U_OJO = 0.425                       # ojos a 0,43 del medio ancho (foto de frente)
T_OREJA, Y_OREJA = 0.776, -(360 - 376) / 977 * H   # oreja: foto de perfil, centro en x≈360

def g(v, s): return math.exp(-(v / s) ** 2)

# ---------- Geometría ----------
ts = np.concatenate([np.linspace(0, 0.56, 100, endpoint=False), np.linspace(0.56, 1, 130)])  # más anillos en la cabeza
NR, NS = len(ts), 192
tR, _, fR = tabla([(y, 0, x) for y, x in ROSTRO], 1015, 977)
tL, _, fL = tabla([(y, 0, x) for y, x in LISO], 1015, 977)
tS, bS, fS = VISTAS['perfil_d'][1]
t_ini, t_fin = tperfil(392), tperfil(135)

def frente_px(t, detallado):
    # borde delantero en la foto de perfil: el liso o el real (con nariz y labios) en la cara
    f = np.interp(t, tS, fS)
    if t_ini <= t <= t_fin:
        f = np.interp(t, tR, fR) if detallado else np.interp(t, tL, fL)
    return f

anillos = []
for t in ts:
    tf = t_frente(t)
    l, r = interp(VISTAS['frente'][1], tf); lb, rb = interp(VISTAS['espalda'][1], t)
    W = ((r - l) / 2 / 922 + (rb - lb) / 2 / 870) / 2 * H
    bk = np.interp(t, tS, bS)
    Yf = -(frente_px(t, False) - 376) / 977 * H; Yb = -(bk - 376) / 977 * H
    relieve = (frente_px(t, True) - frente_px(t, False)) / 977 * H   # nariz, labios, mentón (en la línea media)
    if t > 0.62: nf, nb = 1.8, 2.3      # cabeza: cara más aguzada que la nuca
    elif t > 0.56: nf, nb = 2.1, 2.2    # cuello
    elif t > 0.24: nf, nb = 3.0, 3.0    # hombros y pecho
    else: nf, nb = 2.6, 2.6             # base
    anillos.append([t, max(W, 0.004), Yf, Yb, nf, nb, relieve])

# Suavizado a lo largo de la altura: las tablas medidas son tramos rectos y dejaban escalones.
def suavizar(col, sigma):
    v = np.array([r[col] for r in anillos]); out = []
    for t in ts:
        w = np.exp(-((ts - t) / sigma) ** 2)
        out.append((w * v).sum() / w.sum())
    for r, x in zip(anillos, out): r[col] = x
for col in (1, 2, 3): suavizar(col, 0.010)
suavizar(6, 0.004)
# Coronilla redondeada (el suavizado la achataba)
T_DOMO = 0.93
ref = next(r for r in anillos if r[0] >= T_DOMO)
for r in anillos:
    if r[0] > T_DOMO:
        f = math.sqrt(max(0.0, 1 - ((r[0] - T_DOMO) / (1.004 - T_DOMO)) ** 2))
        yc = (ref[2] + ref[3]) / 2; D = (ref[3] - ref[2]) / 2
        r[1] = max(ref[1] * f, 0.004); r[2] = yc - D * f; r[3] = yc + D * f

def ancho_rasgo(t):
    # qué tan ancho se reparte el relieve de la línea media: estrecho en la nariz, más ancho en mentón y frente
    # nariz: aletas anchas abajo (0,755), puente angosto arriba (0,80)
    return float(np.interp(t, [0.6, 0.68, 0.70, 0.735, 0.755, 0.77, 0.79, 0.805, 0.82, 0.84, 0.9], [0.42, 0.4, 0.32, 0.3, 0.26, 0.19, 0.13, 0.13, 0.25, 0.35, 0.45]))

def ss(a, b, v):  # paso suave de 0 a 1 entre a y b
    x = min(max((v - a) / (b - a), 0.0), 1.0); return x * x * (3 - 2 * x)

def rostro(t, u):
    """Desplazamiento hacia delante (m) en la cara, para la altura t y la posición lateral u."""
    d = 0.0
    for su in (-1, 1):
        uu = u - su * U_OJO
        d += -0.013 * g(uu, 0.17) * g(t - T_OJO, 0.024)          # cuenca del ojo
        d += 0.007 * g(uu, 0.085) * g(t - T_OJO, 0.010)          # globo del ojo
        d += -0.002 * g(uu, 0.12) * g(t - T_OJO - 0.014, 0.004)  # pliegue del párpado superior
        d += 0.0015 * g(uu, 0.10) * g(t - T_OJO + 0.012, 0.005)  # párpado inferior
        d += 0.004 * g(u - su * 0.38, 0.26) * g(t - T_CEJA, 0.013)  # arco de la ceja
        d += 0.004 * g(u - su * 0.55, 0.20) * g(t - 0.785, 0.03)    # pómulo
        d += 0.004 * g(u - su * 0.13, 0.06) * g(t - T_NARIZ, 0.012)  # aleta de la nariz
        d += -0.003 * g(u - su * 0.17, 0.05) * g(t - T_BOCA, 0.010)  # comisura
        # surco nasogeniano: de la aleta de la nariz a la comisura
        k = min(max((t - 0.70) / 0.065, 0), 1); uc = 0.24 - 0.04 * k
        d += -0.0022 * g(u - su * uc, 0.035) * (1 if 0.69 < t < 0.775 else 0)
    d += -0.002 * g(u, 0.17) * g(t - T_BOCA, 0.004)                 # línea entre los labios
    d += -0.0012 * g(u, 0.035) * g(t - 0.735, 0.012)                # surco del labio superior
    return d

def dist_triangulo(p, a, b, c):
    """Distancia con signo (negativa dentro) de p al triángulo abc, en 2D."""
    def seg(p, a, b):
        ab = (b[0] - a[0], b[1] - a[1]); ap = (p[0] - a[0], p[1] - a[1])
        h = min(max((ap[0] * ab[0] + ap[1] * ab[1]) / (ab[0] ** 2 + ab[1] ** 2), 0), 1)
        return math.hypot(ap[0] - h * ab[0], ap[1] - h * ab[1])
    def lado(p, a, b): return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    d = min(seg(p, a, b), seg(p, b, c), seg(p, c, a))
    s1, s2, s3 = lado(p, a, b), lado(p, b, c), lado(p, c, a)
    dentro = (s1 >= 0 and s2 >= 0 and s3 >= 0) or (s1 <= 0 and s2 <= 0 and s3 <= 0)
    return -d if dentro else d

# Solapas del cuello de la camisa (foto de frente): de junto al cuello hasta la punta, en (u, t)
SOLAPA = ((0.12, 0.575), (0.52, 0.36), (0.10, 0.41))
# Línea del nacimiento del pelo según hacia dónde mira el punto (1 = frente, 0 = lado, -1 = nuca)
def nacimiento_pelo(f): return float(np.interp(f, [-1, -0.5, 0, 0.3, 0.6, 1], [0.66, 0.70, 0.83, 0.86, 0.90, 0.915]))
# Borde superior del cuello de la camisa (más alto en la nuca, abierto adelante)
def borde_cuello(f): return float(np.interp(f, [-1, 0, 0.7, 1], [0.635, 0.60, 0.575, 0.57]))

bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------- Relieve fino sacado de las fotos (solo forma, nunca color) ----------
# En las fotos, lo oscuro es hueco (cuencas, fosas nasales, labios, surcos del pelo y del
# cuello) y lo claro es saliente. Se toma la luminancia, se le quita lo de escala grande
# (filtro paso alto) y se usa como desplazamiento de unos milímetros.
def cargar_relieve(archivo, sigma=10):
    im = bpy.data.images.load(os.path.join(FOTOS, archivo)); w, h = im.size
    px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); bpy.data.images.remove(im)
    px = px.reshape(h, w, 4)[::-1]   # fila 0 arriba
    lum = (0.3 * px[..., 0] + 0.59 * px[..., 1] + 0.11 * px[..., 2])
    del px
    lum = lum[:h // 4 * 4, :w // 4 * 4].reshape(h // 4, 4, w // 4, 4).mean(axis=(1, 3))   # a 768 px de ancho
    k = np.exp(-0.5 * (np.arange(-3 * sigma, 3 * sigma + 1) / sigma) ** 2); k /= k.sum()
    borroso = np.apply_along_axis(lambda r: np.convolve(r, k, 'same'), 1, lum)
    borroso = np.apply_along_axis(lambda r: np.convolve(r, k, 'same'), 0, borroso)
    # paso bajo leve: quita el grano y los brillos puntuales de la foto
    k2 = np.exp(-0.5 * (np.arange(-4, 5) / 1.6) ** 2); k2 /= k2.sum()
    lum = np.apply_along_axis(lambda r: np.convolve(r, k2, 'same'), 1, lum)
    lum = np.apply_along_axis(lambda r: np.convolve(r, k2, 'same'), 0, lum)
    alto = lum - borroso
    return np.clip(alto / (alto.std() * 2.5), -1, 1)
RELIEVE = {v: cargar_relieve(a) for v, (a, _) in VISTAS.items()}

def muestra(vista, px, py):
    m = RELIEVE[vista]; h, w = m.shape
    xi = min(max(px, 0), w - 1.001); yi = min(max(py, 0), h - 1.001)
    x0, y0 = int(xi), int(yi); fx, fy = xi - x0, yi - y0
    return (m[y0, x0] * (1 - fx) * (1 - fy) + m[y0, x0 + 1] * fx * (1 - fy)
            + m[y0 + 1, x0] * (1 - fx) * fy + m[y0 + 1, x0 + 1] * fx * fy)

def relieve_fotos(t, xb, yb, W, Yf, Yb, c, s):
    """Mezcla el relieve de las 4 fotos según hacia dónde mira el punto; 0 en los bordes de cada foto."""
    total = peso_t = 0.0
    tf = t_frente(t)
    a, b = interp(VISTAS['frente'][1], tf); u = (xb + W) / (2 * W)
    w = max(0.0, -s) ** 2 * ss(0.06, 0.16, u) * (1 - ss(0.84, 0.94, u))
    if w > 0: total += w * muestra('frente', a + u * (b - a), 930 - tf * 922); peso_t += w
    a, b = interp(VISTAS['espalda'][1], t); u = (W - xb) / (2 * W)
    w = max(0.0, s) ** 2 * ss(0.06, 0.16, u) * (1 - ss(0.84, 0.94, u)) * 0.8
    if w > 0: total += w * muestra('espalda', a + u * (b - a), 915 - t * 870); peso_t += w
    v = (yb - Yf) / (Yb - Yf); borde = ss(0.04, 0.12, v) * (1 - ss(0.88, 0.96, v))
    w = max(0.0, -c) ** 2 * borde
    if w > 0: total += w * muestra('perfil_d', 376 - yb / H * 977, 1015 - t * 977); peso_t += w
    a, b = interp(VISTAS['perfil_i'][1], t)
    w = max(0.0, c) ** 2 * borde * 0.7
    if w > 0: total += w * muestra('perfil_i', a + v * (b - a), 1000 - t * 920); peso_t += w
    return total / peso_t if peso_t > 0.05 else 0.0

bm = bmesh.new()
filas = []
for t, W, Yf, Yb, nf, nb, relieve in anillos:
    yc, D = (Yf + Yb) / 2, (Yb - Yf) / 2
    Wc = W - 0.010 * (g(t - T_OREJA, 0.05) if t > 0.6 else 0.0)   # el ancho de frente incluía las orejas
    fila = []
    for k in range(NS):
        th = 2 * math.pi * k / NS; c, s = math.cos(th), math.sin(th)
        n = nf if s < 0 else nb
        x = Wc * math.copysign(abs(c) ** (2 / n), c)
        y = yc + D * math.copysign(abs(s) ** (2 / n), s)
        xb, yb = x, y          # posición base, para leer las fotos
        u = x / Wc; fr = -s   # fr: 1 al frente, -1 atrás
        rl = math.hypot(x, y - yc) or 1.0; rx, ry = x / rl, (y - yc) / rl   # dirección hacia fuera
        hacia_fuera = 0.0
        if t > 0.6 and s < 0:   # cara
            y -= relieve * g(u, ancho_rasgo(t)) + rostro(t, u) * min(1.0, -s * 2)
        if t > 0.6:
            # Pelo: volumen sobre el cráneo con borde marcado y mechones peinados hacia atrás
            m = ss(nacimiento_pelo(fr), nacimiento_pelo(fr) + 0.03, t)
            hacia_fuera += m * 0.005   # los mechones salen del relieve de las fotos
            # Orejas: pabellón saliente con la concha hundida
            lado = abs(c) ** 2
            hacia_fuera += lado * (0.024 * g(t - T_OREJA, 0.035) * g(y - Y_OREJA, 0.02)
                                   - 0.009 * g(t - T_OREJA + 0.004, 0.014) * g(y - Y_OREJA + 0.003, 0.009))
        if 0.5 < t < 0.65:
            # Cuello de la camisa: banda levantada con el borde superior marcado; abierto adelante
            tb = borde_cuello(fr)
            banda = ss(tb - 0.04, tb - 0.033, t) * (1 - ss(tb - 0.004, tb, t))
            if fr > 0.75: banda *= ss(0.18, 0.28, abs(u))
            hacia_fuera += 0.006 * banda
        if 0.3 < t < 0.6 and s < 0:
            # Solapas: dos placas en V sobre el pecho
            p = (abs(u) * Wc, t * H)
            a, b, cc = [(uu * Wc, tt * H) for uu, tt in SOLAPA]
            sd = dist_triangulo(p, a, b, cc)
            y -= 0.006 * (1 - ss(-0.004, 0.0015, sd)) * min(1.0, -s * 1.5)
        if t > 0.04:
            amp = 0.0032 if t > 0.6 else 0.0022   # más en la cabeza
            hacia_fuera += amp * relieve_fotos(t, xb, yb, Wc, Yf, Yb, c, s)
        x += rx * hacia_fuera; y += ry * hacia_fuera
        fila.append(bm.verts.new((x, y, t * H)))
    filas.append(fila)
for i in range(NR - 1):
    for k in range(NS):
        k2 = (k + 1) % NS
        bm.faces.new((filas[i][k], filas[i][k2], filas[i + 1][k2], filas[i + 1][k]))
tope = bm.verts.new((0, sum(v.co.y for v in filas[-1]) / NS, H + 0.003))
for k in range(NS): bm.faces.new((filas[-1][k], filas[-1][(k + 1) % NS], tope))
base = bm.verts.new((0, sum(v.co.y for v in filas[0]) / NS, 0))
for k in range(NS): bm.faces.new((filas[0][(k + 1) % NS], filas[0][k], base))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.normal_update(); bm.verts.index_update()

me = bpy.data.meshes.new('Busto'); bm.to_mesh(me); bm.free()
for p in me.polygons: p.use_smooth = True
ob = bpy.data.objects.new('Busto', me); bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob; ob.select_set(True)

# ---------- UV (para hornear el material) ----------
# Las fotos ya no se usan como textura: solo sirvieron para medir la forma.
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
bpy.ops.object.mode_set(mode='OBJECT')

# ---------- Material procedural de bronce (nodos de Blender) ----------
def nodo(nt, tipo, x, y, **props):
    n = nt.nodes.new(tipo); n.location = (x, y)
    for k, v in props.items(): setattr(n, k, v)
    return n

def E(n, nom): return next(s for s in n.inputs if s.name == nom and s.type == 'RGBA')
def S(n): return next(s for s in n.outputs if s.name == 'Result' and s.type == 'RGBA')

mat = bpy.data.materials.new('Bronce_patina')
if not mat.node_tree: mat.use_nodes = True
nt = mat.node_tree; L = nt.links
bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); bsdf.location = (600, 0)
coord = nodo(nt, 'ShaderNodeTexCoord', -1200, 0)
# Manchas de pátina: ruido grande + ruido fino
ruido = nodo(nt, 'ShaderNodeTexNoise', -900, 200); ruido.inputs['Scale'].default_value = 9; ruido.inputs['Detail'].default_value = 8; ruido.inputs['Roughness'].default_value = 0.6
fino = nodo(nt, 'ShaderNodeTexNoise', -900, -150); fino.inputs['Scale'].default_value = 60; fino.inputs['Detail'].default_value = 4
L.new(coord.outputs['Object'], ruido.inputs['Vector']); L.new(coord.outputs['Object'], fino.inputs['Vector'])
rampa = nodo(nt, 'ShaderNodeValToRGB', -600, 200)
e = rampa.color_ramp.elements
e[0].position, e[0].color = 0.35, (0.10, 0.045, 0.018, 1)   # bronce oscuro
e[1].position, e[1].color = 0.70, (0.48, 0.26, 0.11, 1)     # bronce claro
L.new(ruido.outputs['Fac'], rampa.inputs['Fac'])
# Huecos más oscuros (ojos, comisuras, bajo la nariz, pliegues): oclusión ambiental
ao = nodo(nt, 'ShaderNodeAmbientOcclusion', -600, -150); ao.inputs['Distance'].default_value = 0.03
ao_r = nodo(nt, 'ShaderNodeMapRange', -400, -150); ao_r.inputs['From Min'].default_value = 0.4; ao_r.inputs['To Min'].default_value = 0.35
L.new(ao.outputs['AO'], ao_r.inputs['Value'])
color = nodo(nt, 'ShaderNodeMix', -200, 150, data_type='RGBA', blend_type='MULTIPLY')
color.inputs['Factor'].default_value = 1.0
L.new(rampa.outputs['Color'], E(color,'A')); L.new(ao_r.outputs['Result'], E(color,'B'))
grano = nodo(nt, 'ShaderNodeMix', 50, 150, data_type='RGBA', blend_type='OVERLAY')
grano.inputs['Factor'].default_value = 0.15
L.new(S(color), E(grano,'A')); L.new(fino.outputs['Color'], E(grano,'B'))
L.new(S(grano), bsdf.inputs['Base Color'])
bsdf.inputs['Metallic'].default_value = 0.75
rug = nodo(nt, 'ShaderNodeMapRange', 300, -200); rug.inputs['To Min'].default_value = 0.3; rug.inputs['To Max'].default_value = 0.55
L.new(ruido.outputs['Fac'], rug.inputs['Value']); L.new(rug.outputs['Result'], bsdf.inputs['Roughness'])
# Relieve leve de la superficie (solo en Blender)
relieve = nodo(nt, 'ShaderNodeBump', 300, -400); relieve.inputs['Strength'].default_value = 0.15; relieve.inputs['Distance'].default_value = 0.001
L.new(fino.outputs['Fac'], relieve.inputs['Height']); L.new(relieve.outputs['Normal'], bsdf.inputs['Normal'])
me.materials.append(mat)

# ---------- Horneado del color para el visor ----------
# El visor (glTF) no entiende nodos procedurales: se hornea el color a una imagen.
esc = bpy.context.scene
esc.render.engine = 'CYCLES'; esc.cycles.samples = 16; esc.cycles.device = 'CPU'
LADO = 2048
img = bpy.data.images.new('Bronce_horneado', LADO, LADO)
tex = nodo(nt, 'ShaderNodeTexImage', 600, 400); tex.image = img
emis = nodo(nt, 'ShaderNodeEmission', 900, 300)
salida = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
enlace_bsdf = salida.inputs['Surface'].links[0]
L.new(S(grano), emis.inputs['Color'])
L.new(emis.outputs['Emission'], salida.inputs['Surface'])   # hornear el color tal cual, sin luz
nt.nodes.active = tex
bpy.ops.object.bake(type='EMIT', margin=8, use_clear=True)
L.new(bsdf.outputs['BSDF'], salida.inputs['Surface'])        # se restaura el material
nt.nodes.remove(emis)
img.filepath_raw = os.path.join(SALIDA, 'busto-bronce.jpg'); img.file_format = 'JPEG'; img.save()

# Reducción para el visor (en el .blend queda la malla completa, sin aplicar)
dec = ob.modifiers.new('Reducir_para_visor', 'DECIMATE'); dec.ratio = 0.4
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SALIDA, 'busto.blend'))

# GLB: copia del material con la imagen horneada en lugar de los nodos
mglb = bpy.data.materials.new('Bronce_patina_visor')
if not mglb.node_tree: mglb.use_nodes = True
b2 = next(n for n in mglb.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
t2 = mglb.node_tree.nodes.new('ShaderNodeTexImage'); t2.image = img
mglb.node_tree.links.new(t2.outputs['Color'], b2.inputs['Base Color'])
b2.inputs['Metallic'].default_value = 0.6; b2.inputs['Roughness'].default_value = 0.42
me.materials[0] = mglb
bpy.ops.export_scene.gltf(filepath=os.path.join(SALIDA, 'busto.glb'), export_format='GLB',
    export_yup=True, export_apply=True, export_texcoords=True, export_normals=True,
    export_animations=False, export_draco_mesh_compression_enable=False)
dg = bpy.context.evaluated_depsgraph_get()
tri = sum(len(p.vertices) - 2 for p in ob.evaluated_get(dg).data.polygons)
print('LISTO', len(me.vertices), 'vértices;', tri, 'triángulos en el GLB; alto', H, 'm')
