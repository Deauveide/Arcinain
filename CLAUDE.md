# CLAUDE.md — Museo Rayo, recorrido virtual 3D

Instrucciones para Claude Code en este proyecto. Léelo antes de tocar código.

## Qué es
Recorrido virtual en 3D del Museo Rayo de Roldanillo (Valle del Cauca). Escritorio, celular y VR (Meta Quest, WebXR). La arquitectura la modela el usuario en Blender y llega como `sala.glb` (exportado con el glTF 2.0 integrado de Blender). Hasta entonces, el código usa una sala provisional generada por script con la misma convención de nombres.

Especificación completa: `docs/especificacion.md`. Decisiones y su estado: `docs/decisiones.md`. Contrato con Blender: sección correspondiente en `README.md`.

## Idioma
- Respuestas al usuario, comentarios de código, textos de la interfaz (`viewer/data/i18n/es.json`) y documentación: **español** con tildes completas.
- Identificadores de código y nombres técnicos en su forma original (`PARADA_01`, `WebXR`, `NeutralToneMapping`).

## Reglas de trabajo
1. **Por fases.** Se trabaja en las fases 1 a 7 de `docs/especificacion.md`. Al terminar cada una, paro, digo qué probar y espero la confirmación del usuario antes de iniciar la siguiente.
2. **Sin commits ni push sin pedirlo.** No crear commits por iniciativa propia.
3. **Se versiona todo lo que está en la carpeta del proyecto (D-35).** Incluye `blender/` (`.blend` y GLB de trabajo), `node_modules/` y `.claude/`. Única excepción en `.gitignore`: `server/.env` (secretos). La música de las salas (D-56) también se sube, por decisión del usuario. Los originales TIFF/PSD/RAW de obras viven fuera de la carpeta del proyecto, por el límite de 100 MB por archivo de GitHub: `C:\Users\Davi\Documents\Antigravity\Museo-originales\` (ver `README.md`).
4. **Versiones de librerías.** Fijadas con versión exacta. Antes de fijar una, verificar con `npm view <paquete> time --json` que la versión tenga **al menos dos semanas** de publicada. No usar `latest` ni rangos.
5. **Sin paso de build para el visor.** HTML, CSS y JS vanilla, módulos ES con `importmap`. Librerías en `viewer/vendor/` con rutas locales.
6. **Sin dependencias de terceros en runtime** (fuentes, CDN, analítica). Todo se sirve desde el propio dominio.
7. **Sin cookies de seguimiento.** Estadísticas anónimas (ver especificación).
8. **Compatibilidad.** Chrome/Edge/Firefox escritorio, Safari iOS, Chrome Android, navegador del Meta Quest. En iOS no hay WebXR: ocultar el botón "Entrar en VR".
9. **WebXR exige HTTPS** (o `localhost`). Nunca dar `http://IP-local` como solución para VR.
10. **Contrato de nombres.** `SPAWN`, `OBRA_xx`, `PARADA_xx`, `COL_*`, `PISO_*`, `ZONA_*` son sagrados: el código los reconoce exactamente así. Si cambia el contrato, se cambia primero en el README y en `docs/decisiones.md`.
11. **El GLB se reemplaza sin tocar lógica.** Cualquier cambio que obligue a tocar `js/` para usar el modelo real es un bug de diseño.

## Estructura
```
viewer/        visor estático (Three.js, WebXR)
  index.html, css/, js/, data/ (obras.json, modulos.json, recorrido.json: GENERADOS; i18n/), assets/, vendor/
contenido/     fuente de verdad del contenido: museo.md, recorrido.md, moduloN/ (modulo.md, intro.ogg, OBRA_xx/ficha.md + imagen + audio) — ver docs/especificacion.md, sección 4
server/        backend opcional (Fastify) — fase 7
tools/         scripts Node: optimización, derivados de imágenes, validación, sala provisional
docs/          especificación y decisiones
blender/       archivos fuente de Blender (.blend y GLB de trabajo, versionados); ver docs/especificacion.md, sección 10.1
README.md      guía de uso y contrato con Blender
```

## Convenciones de código
- Comentarios en español, explicando el *porqué* cuando no sea obvio.
- Un solo renderer, un solo loop de animación.
- Nada de sombras en tiempo real ni postprocesado pesado.
- Presupuesto de escena: < ~100 000 triángulos, pocos draw calls (fusionar mallas estáticas).
- Textos visibles siempre pasan por `i18n.js`; nunca literales en el HTML de la lógica.
- Respetar `prefers-reduced-motion`.

## Estado
- **Fase 0 (especificación): completada y confirmada por el usuario** (31/10/2026). Repositorio: https://github.com/Deauveide/Arcinain (remoto `origin`; avances subidos el 13/11/2026).
- **Fase 1 (base del visor): implementada.** Colisiones (D-34) arregladas el 11/11/2026 (sala octogonal, colisión por triángulos) y FOV reducido (D-24); falta que el usuario lo pruebe.
- **Replanteo de módulos y contenido (3/11/2026): diseño aprobado y escrito** en `docs/especificacion.md` (secciones 4, 5, 6.3), README y `decisiones.md` (D-27 a D-34). Un solo `sala.glb` con módulos `ZONA_moduloN`; contenido en `contenido/` (una carpeta por obra, `ficha.md`); narración de módulo con reanudación; tour único en `recorrido.md`. Geometría definida el 13/11/2026 (D-36, D-41): 5 cúpulas con pasillos en `blender/Museo cupulas.blend`; salas (D-43): 1 central con recortes de prensa y biografía, donde aparece el visitante; 2 sur, 3 norte, 4 este, 5 oeste; muros gris oscuro (D-44); 8 recortes en la sala 1 (2 por pared); 35 obras en las salas 2 a 5 (D-45, 30/11/2026): 9, 9, 9 y 8 (`OBRA_09…17`, `18…26`, `27…35`, `36…43`), 3 en la pared del fondo (2 en la sala 5) y 1 centrada en cada una de las otras 6; 43 nodos `OBRA_xx` en total, cada una con su ficha, tótem curatorial `CURATORIAL_moduloN`, D-37). Marcos, ficha a 6 cm a la izquierda, lámpara y halo cálidos y texto del tótem: hechos en `viewer/js/presentacion.js` con textos de ejemplo (D-38, D-39). Escena optimizada con `tools:optimizar` (D-40). **Falta que el usuario pase los datos reales** (fichas, imágenes, texto curatorial por sala) y que pruebe. Aún no implementado en el visor: narración por módulo, tour y lectura de `contenido/` (fase 2 en adelante).
- **Fase 2b (realismo visual, 6.11, D-46 a D-51): en curso** (7/12/2026). Hecho: texturas PBR CC0 en Blender, luz horneada (`tools/blender/materiales-y-luz.py`, 1024 px por memoria) aplicada en `viewer/js/ambiente.js`, mapa de entorno, tipografías en `viewer/assets/fuentes/` (falta usarlas en fichas y CSS). Falta: marcos con moldura, movimiento suave, horneado a 2048 px si hay memoria.
- **Obras reales (D-52, 7/12/2026):** 33 obras de `obras y fichas/` en las salas 2 a 5 (`OBRA_09…41`) a su medida. Pedido pendiente del usuario: tocar una obra para verla en detalle (modo detalle de la fase 2).
- **11/12/2026:** OBRA_26 girada 90°; textos curatoriales de las 5 salas en `contenido/moduloN/modulo.md` → `npm run tools:modulos` (D-54, por revisar con el usuario); visor publicado en GitHub Pages con Actions (D-55); música por sala, también en línea (D-56); link permanente para celular: https://oniro0501.github.io/museo-arcinain/ (copia de `viewer/`, se actualiza a mano).
- Fases 2–7: pendientes.

## Datos del usuario (confirmados)
- Tiene dominio propio (nombre por confirmar) para el túnel de Cloudflare (fase 7).
- Las obras ya están digitalizadas; el formato de los originales aún no está definido. Los datos van en `contenido/moduloN/OBRA_xx/ficha.md` (el CSV `docs/obras-tabla.csv` queda reemplazado, D-28).
- Voz en off en español; por ahora audios de prueba.
- Modelo de Quest: aún no definido.
- Modelado en **Blender** (no 3ds Max).

## Comandos
- `npm install` · `npm run tools:sala` · `npm run viewer` (detalle en `README.md`).
- Tras exportar de Blender a `blender/sala-export.glb`: `npm run tools:optimizar` → `npm run tools:colisiones`.
- Pendientes: `tools:obras`, `tools:validar` (fases 2 y 6), backend (fase 7).
