// Genera viewer/data/modulos.json a partir de contenido/moduloN/modulo.md (especificación, 4.3).
// Es la parte de módulos que hará tools:obras en la fase 2; mientras tanto basta con este script.
//
// modulo.md: encabezado con `titulo` (y opcional `texto_curatorial`); el texto debajo es la
// introducción del módulo. El tótem CURATORIAL_moduloN muestra texto_curatorial o, si falta, la
// introducción. Cada línea del cuerpo es un párrafo en el tótem.
//
// Uso: node tools/generar-modulos.mjs   (npm run tools:modulos)

import { readFile, readdir, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const CONTENIDO = resolve(RAIZ, 'contenido');

/** Separa el encabezado (clave: valor, una por línea) del cuerpo. */
function leerMarkdown(texto) {
  const m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/.exec(texto);
  if (!m) return { datos: {}, cuerpo: texto.trim() };
  const datos = {};
  for (const linea of m[1].split(/\r?\n/)) {
    const i = linea.indexOf(':');
    if (i > 0) datos[linea.slice(0, i).trim()] = linea.slice(i + 1).trim();
  }
  return { datos, cuerpo: m[2].trim() };
}

const carpetas = (await readdir(CONTENIDO, { withFileTypes: true }))
  .filter((d) => d.isDirectory() && /^modulo\d+$/.test(d.name))
  .map((d) => d.name)
  .sort((a, b) => Number(a.slice(6)) - Number(b.slice(6)));

const modulos = [];
for (const id of carpetas) {
  const archivo = resolve(CONTENIDO, id, 'modulo.md');
  if (!existsSync(archivo)) {
    console.warn(`${id}: falta modulo.md; el tótem mostrará el texto de ejemplo.`);
    continue;
  }
  const { datos, cuerpo } = leerMarkdown(await readFile(archivo, 'utf8'));
  // Párrafos: una línea del archivo = un párrafo (las líneas en blanco se ignoran)
  const introduccion = cuerpo.split(/\r?\n/).map((l) => l.trim()).filter(Boolean).join('\n');
  const n = id.slice(6);
  modulos.push({
    id,
    zona: `ZONA_${id}`,
    parada: `PARADA_${id}`,
    titulo: { es: datos.titulo ?? `Sala ${n}` },
    introduccion: { es: introduccion },
    ...(datos.texto_curatorial ? { texto_curatorial: { es: datos.texto_curatorial } } : {}),
    audio: null,
  });
  console.log(`${id}: ${datos.titulo} (${introduccion.length} caracteres)`);
}

await writeFile(resolve(RAIZ, 'viewer/data/modulos.json'), JSON.stringify(modulos, null, 2) + '\n', 'utf8');
console.log(`${modulos.length} módulos escritos en viewer/data/modulos.json.`);
