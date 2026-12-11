# Coloca OBRA_xx y PARADA_xx de las salas 2 a 5 según blender/disposicion-obras.json (D-52).
# Uso: blender -b "blender/Museo cupulas.blend" --factory-startup --python-exit-code 1 --python tools/blender/colocar-obras.py
#
# La disposición la escribe tools/importar-obras-salas.mjs: por sala, la lista de paredes en orden de
# visita (se entra y se avanza por la izquierda), y por pared 1 o 2 obras con su ancho real.
# Cada obra ocupa en el muro un "grupo": ficha (0,24 m) + 6 cm + marco + lienzo + marco; la obra va a
# la derecha del centro de su grupo. Una obra sola queda centrada en el muro; dos, separadas 0,35 m.
# Los paneles provisionales (Panel_obra_placeholder) de esas salas se quitan: los lienzos van al muro.
import bpy, json, math, os
from mathutils import Vector

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DISP = json.load(open(os.path.join(RAIZ, 'blender', 'disposicion-obras.json'), encoding='utf-8'))

APOTEMA = 5.48          # m, centro de la cúpula a la cara interior del muro
DESPEGUE = 0.02         # m, el nodo queda apenas delante del muro (el marco sobresale 3,5 cm)
ALTURA = 1.60           # m, centro de las obras (lienzos de hasta 1,60 m: borde inferior a 0,80 m)
DIST_PARADA = 2.6       # m, de la obra a su parada
FICHA, SEP, MARCO = 0.24, 0.06, 0.05
HUECO = 0.35            # m, entre dos grupos de una misma pared
ANCHO_UTIL = 4.40       # m, del muro (4,54 m) menos las esquinas

objs = bpy.data.objects
contrato = bpy.data.collections['Contrato']
plantilla_obra = objs['OBRA_09'].copy()
plantilla_parada = objs['PARADA_09'].copy()
for i in range(9, 65):
    for p in ('OBRA', 'PARADA'):
        o = objs.get(f'{p}_{i:02d}')
        if o: objs.remove(o, do_unlink=True)

def norm_ang(a): return (a + 180) % 360 - 180

for modulo, paredes in DISP.items():
    m = int(modulo.replace('modulo', ''))
    cup = bpy.data.collections[f'Cupula_{m}']
    for p in [o for o in cup.objects if o.name.startswith(f'C{m}_Panel_')]:
        d = p.data; objs.remove(p, do_unlink=True)
        if d.users == 0: bpy.data.meshes.remove(d)
    zona = objs[f'ZONA_modulo{m}'].matrix_world.translation
    C = Vector((zona.x, zona.y, 0))
    puerta = math.degrees(math.atan2(-C.y, -C.x))
    assert len(paredes) == 7, f'{modulo}: se esperaban 7 paredes'
    for k, pared in zip(range(7, 0, -1), paredes):
        phi = puerta + k * 45
        n = Vector((math.cos(math.radians(phi)), math.sin(math.radians(phi)), 0))
        derecha = Vector((n.y, -n.x, 0))
        grupos = [FICHA + SEP + 2 * MARCO + o['ancho'] for o in pared]
        total = sum(grupos) + HUECO * (len(grupos) - 1)
        assert total <= ANCHO_UTIL, f'{modulo}: la pared con {[o["id"] for o in pared]} mide {total:.2f} m'
        x = -total / 2
        rot = math.radians(norm_ang(phi + 90))
        for o, g in zip(pared, grupos):
            centro_obra = x + FICHA + SEP + MARCO + o['ancho'] / 2   # la ficha va a la izquierda
            base = C + derecha * centro_obra
            ob = plantilla_obra.copy(); ob.name = o['id']
            ob.location = base + n * (APOTEMA - DESPEGUE) + Vector((0, 0, ALTURA))
            ob.rotation_euler = (0, 0, rot); contrato.objects.link(ob)
            pa = plantilla_parada.copy(); pa.name = o['id'].replace('OBRA', 'PARADA')
            pa.location = base + n * (APOTEMA - DESPEGUE - DIST_PARADA)
            pa.rotation_euler = (0, 0, math.radians(norm_ang(phi - 90))); contrato.objects.link(pa)
            print(modulo, o['id'], f'pared {8 - k}', f'{o["alto"]} × {o["ancho"]} m', f'desde el centro del muro {centro_obra:+.2f} m')
            x += g + HUECO

# Sala 1: también sin paneles provisionales; asomaban como bordes blancos detrás de los marcos
# de los recortes (pedido del usuario, 7/12/2026)
for p in [o for o in bpy.data.collections['Cupula_1'].objects if o.name.startswith('C1_Panel_')]:
    d = p.data; objs.remove(p, do_unlink=True)
    if d.users == 0: bpy.data.meshes.remove(d)

n_obras = sum(1 for o in objs if o.name.startswith('OBRA_') and o.users_collection)
print('OBRA_ en el archivo:', n_obras)
bpy.ops.wm.save_mainfile()
print('LISTO_COLOCAR')
