// Importa las 33 obras de "obras y fichas/" a las salas 2 a 5 (D-52).
//
// Las fotos vienen en pares: primero la ficha técnica, luego la obra (1→2, 3→4, …, 65→66).
// Los datos de cada ficha se transcribieron a mano en la tabla OBRAS (abajo). Este script:
//   1. Escribe contenido/moduloN/OBRA_xx/ficha.md e imagen.jpg (foto enderezada, 2400 px).
//   2. Escribe viewer/assets/obras/web/OBRA_xx.jpg (1600 px) y agrega las obras a viewer/data/obras.json.
//   3. Escribe blender/disposicion-obras.json: qué obra va en qué pared y su ancho real,
//      para tools/blender/colocar-obras.py.
// Medidas: la ficha dice "A cm × B cm" sin indicar cuál es el alto; el alto es la medida que
// coincide con el lado largo de la foto ya enderezada.
//
// Uso: node tools/importar-obras-salas.mjs

import sharp from 'sharp';
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const ORIGEN = resolve(RAIZ, 'obras y fichas');

// foto: número de la foto de la obra (orden alfabético); giro: grados para enderezarla
// medidas: [A, B] en cm tal como dice la ficha
const S = (serie, tema) => ({ serie, tema });
const URBANO_GC = S('Gente del Común', 'Paisaje urbano');
const URBANO_ARL = S('Gente del Común; Arlequín', 'Paisaje urbano');
const TAURO = S('Tauromaquia', 'Paisaje urbano');
const COSMOS = S('Eclosiones internas', 'El Cosmos');
const PLANTAS = S('Plantas típicas', 'Paisaje colombiano');

// Salas en orden de visita; cada pared es una lista de 1 o 2 obras (de izquierda a derecha).
const SALAS = {
  modulo2: [
    [{ foto: 2, codigo: '1119', titulo: 'Cañero en Azul', medidas: [120, 160], ...URBANO_GC },
     { foto: 6, codigo: '1110', titulo: 'Cañero Duro', medidas: [100, 160], ...URBANO_GC }],
    [{ foto: 4, codigo: '1115', titulo: 'Cañero con Arco', medidas: [120, 160], giro: -90, ...URBANO_GC }],
    [{ foto: 18, codigo: '1109', titulo: 'La Pose', medidas: [100, 160], ...URBANO_ARL },
     { foto: 20, codigo: '1106', titulo: 'La Espera', medidas: [100, 160], ...URBANO_ARL }],
    [{ foto: 12, codigo: '1096', titulo: 'Derechazo Frente a la Barrera', medidas: [159.5, 120], giro: 90, ...TAURO, tema: 'Paisaje colombiano' }],
    [{ foto: 8, codigo: '1116', titulo: 'Izquierdazo Oscuro', medidas: [160, 120], giro: 90, ...TAURO },
     { foto: 10, codigo: '1114', titulo: 'Rejoneo al Blanco', medidas: [120, 160], ...TAURO }],
    [{ foto: 14, codigo: '1097', titulo: 'Frente a la Barrera', medidas: [160, 120], giro: 90, ...TAURO }],
    [{ foto: 16, codigo: '1095', titulo: 'Pase de Pecho Amarillo', medidas: [160, 120], giro: 90, ...TAURO }],
  ],
  modulo3: [
    [{ foto: 34, codigo: '1075', titulo: 'Furia Compulsiva #1', medidas: [120, 114], ...COSMOS }],
    [{ foto: 32, codigo: '1094', titulo: 'Furia Compulsiva #2', medidas: [160, 120], ...COSMOS }],
    [{ foto: 30, codigo: '1099', titulo: 'Furia Compulsiva #3', medidas: [160, 120], ...COSMOS }],
    [{ foto: 22, codigo: '1098', titulo: 'Ojos Cósmicos', medidas: [120, 160], ...COSMOS }],
    [{ foto: 28, codigo: '1118', titulo: 'Furia Compulsiva #4', medidas: [120, 160], ...COSMOS }],
    [{ foto: 26, codigo: '1129', titulo: 'Furia Compulsiva #5', medidas: [160, 120], ...COSMOS }],
    [{ foto: 24, codigo: '1122', titulo: 'Furia Compulsiva #6', medidas: [120, 160], ...COSMOS }],
  ],
  modulo4: [
    [{ foto: 38, codigo: '1108', titulo: 'Piñáceas Rojizas', medidas: [160, 100], giro: 90, ...PLANTAS }],
    [{ foto: 40, codigo: '1123', titulo: 'Orquídea Reina', medidas: [100, 160], ...PLANTAS },
     { foto: 44, codigo: '1103', titulo: 'Orquídea Silvestre', medidas: [100, 160], ...PLANTAS }],
    [{ foto: 42, codigo: '1126', titulo: 'Orquídea entre Platanillas', medidas: [160, 100], ...PLANTAS }],
    [{ foto: 52, codigo: '1112', titulo: 'Platanillas Rojas y Amarillas', medidas: [160, 100], ...PLANTAS }],
    [{ foto: 46, codigo: '1107', titulo: 'Orquídeas en Lila', medidas: [100, 150], ...PLANTAS },
     { foto: 48, codigo: '1124', titulo: 'Flores Esquivas', medidas: [100, 160], ...PLANTAS }],
    [{ foto: 50, codigo: '1125', titulo: 'Platanilla Frijolera', medidas: [160, 100], ...PLANTAS }],
    [{ foto: 54, codigo: '1113', titulo: 'Helechos y Veraneras', medidas: [160, 100], ...PLANTAS }],
  ],
  modulo5: [
    [{ foto: 36, codigo: '1111', titulo: 'Flor de Loto', medidas: [160, 100], giro: 180, ...PLANTAS }],
    [{ foto: 58, codigo: '1102', titulo: 'Nenúfares Río Abajo', medidas: [100, 160], ...PLANTAS }],
    [{ foto: 62, codigo: '1128', titulo: 'Nenúfares Gemelos', medidas: [160, 100], giro: 90, ...PLANTAS }],
    [{ foto: 64, codigo: '1120', titulo: 'Nenúfares Mayores', medidas: [160, 100], giro: 180, ...PLANTAS }],
    [{ foto: 60, codigo: '1104', titulo: 'En el Verde Oscuro', medidas: [150, 100], ...PLANTAS }],
    [{ foto: 56, codigo: '1101', titulo: 'En el Río Naranja', medidas: [160, 119.5], ...PLANTAS }],
    [{ foto: 66, codigo: '1100', titulo: 'Río Verde, Puente Caldo', medidas: [160, 120], giro: 90, serie: 'Paisajes', tema: 'Paisaje colombiano' }],
  ],
};

const fotos = (await readdir(ORIGEN)).filter((f) => f.toLowerCase().endsWith('.jpg')).sort();
const obrasJSON = resolve(RAIZ, 'viewer/data/obras.json');
const existentes = JSON.parse(await readFile(obrasJSON, 'utf8')).filter((o) => o.modulo === 'modulo1');
const nuevas = [];
const disposicion = {};
let numero = 9;   // OBRA_01…08 son los recortes de la sala 1

for (const [modulo, paredes] of Object.entries(SALAS)) {
  disposicion[modulo] = [];
  for (const pared of paredes) {
    const enPared = [];
    for (const o of pared) {
      const id = `OBRA_${String(numero++).padStart(2, '0')}`;
      const archivo = fotos[o.foto - 1];
      let img = sharp(resolve(ORIGEN, archivo)).rotate();            // EXIF
      if (o.giro) img = sharp(await img.toBuffer()).rotate(o.giro);  // enderezar
      const { width, height } = await sharp(await img.clone().toBuffer()).metadata();
      const [a, b] = o.medidas;
      const mayor = Math.max(a, b) / 100, menor = Math.min(a, b) / 100;
      const vertical = height >= width;
      const alto = vertical ? mayor : menor, ancho = vertical ? menor : mayor;

      const carpeta = resolve(RAIZ, 'contenido', modulo, id);
      await mkdir(carpeta, { recursive: true });
      await img.clone().resize(2400, 2400, { fit: 'inside' }).jpeg({ quality: 90 }).toFile(resolve(carpeta, 'imagen.jpg'));
      await img.clone().resize(1600, 1600, { fit: 'inside' }).jpeg({ quality: 85 }).toFile(resolve(RAIZ, 'viewer/assets/obras/web', `${id}.jpg`));

      const tecnica = 'Óleo a pincel sobre lienzo';
      const descripcion = `Serie: ${o.serie}. Tema: ${o.tema}. Código JG-AM ${o.codigo}. Medidas según la ficha técnica: ${String(a).replace('.', ',')} × ${String(b).replace('.', ',')} cm.`;
      await writeFile(resolve(carpeta, 'ficha.md'), [
        '---',
        `titulo: ${o.titulo}`,
        'artista: Arcinaín Muñoz',
        'anio: 1991',
        `tecnica: ${tecnica}`,
        `alto_m: ${alto}`,
        `ancho_m: ${ancho}`,
        `serie: ${o.serie}`,
        `tema: ${o.tema}`,
        `codigo: JG-AM ${o.codigo}`,
        'nacionalidad: Colombiano',
        'tipo: plano',
        `foto_original: obras y fichas/${archivo}`,
        `foto_ficha: obras y fichas/${fotos[o.foto - 2]}`,
        '---',
        descripcion,
        '',
      ].join('\n'), 'utf8');

      nuevas.push({
        id, nodo: id, modulo, tipo: 'plano',
        titulo: { es: o.titulo }, artista: { es: 'Arcinaín Muñoz' }, tecnica: { es: tecnica },
        descripcion: { es: descripcion },
        anio: '1991', dimensiones: { alto_m: alto, ancho_m: ancho },
        creditos: `Código JG-AM ${o.codigo}`,
        web: `./assets/obras/web/${id}.jpg`, parada: id.replace('OBRA', 'PARADA'),
      });
      enPared.push({ id, ancho, alto });
      console.log(`${id} ${modulo} ${o.titulo} — ${alto} × ${ancho} m (foto ${o.foto})`);
    }
    disposicion[modulo].push(enPared);
  }
}

await writeFile(obrasJSON, JSON.stringify([...existentes, ...nuevas], null, 2) + '\n', 'utf8');
await writeFile(resolve(RAIZ, 'blender/disposicion-obras.json'), JSON.stringify(disposicion, null, 2) + '\n', 'utf8');
console.log(`${nuevas.length} obras importadas; obras.json tiene ${existentes.length + nuevas.length}.`);
