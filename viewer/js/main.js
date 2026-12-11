// Arranque del visor: detección de dispositivo, modo y calidad, carga de la sala,
// pantalla de inicio y bucle de render.
// Fase 1: escritorio y celular. VR, audio, catálogo y calidad manual llegan en fases posteriores.

import * as THREE from 'three';
import { cargarIdioma, t, aplicarTraducciones } from './i18n.js';
import { cargarSala, crearMarcadoresParada } from './scene.js';
import { cargarContenido, crearPresentacion } from './presentacion.js';
import { Navegacion } from './navigation.js';
import { crearDebug } from './debug.js';
import { aplicarLuzHorneada, crearEntorno } from './ambiente.js';
import { crearMusica } from './musica.js';

const parametros = new URLSearchParams(location.search);
const ES_DEBUG = parametros.get('debug') === '1';

// GLB de la sala: por defecto sala.glb; ?sala=nombre.glb elige otro de viewer/assets/models/
const SALA_SOLICITADA = parametros.get('sala') ?? 'sala.glb';
const NOMBRE_SALA = /^[\w.-]+\.glb$/.test(SALA_SOLICITADA) ? SALA_SOLICITADA : 'sala.glb';

// Perfiles de calidad: tope de pixel ratio y distancia de dibujado (metros)
const PERFILES = {
  bajo: { pixelRatio: 1.0, lejos: 60 },
  medio: { pixelRatio: 1.5, lejos: 100 },
  alto: { pixelRatio: 2.0, lejos: 150 },
};

// Campo de visión vertical (Three.js), en grados (D-24). 55° con la pantalla apaisada da unos 88° de ancho
// en 16:9, cercano a la vista natural; con la pantalla en vertical (aspecto < 0,8) se abre para no perder los lados.
// En pantallas muy anchas se limita además el campo horizontal, para no deformar los bordes.
const FOV_APAISADO = 55;
const FOV_RETRATO = 75;
const FOV_HORIZONTAL_MAX = 90;

/** FOV vertical para un aspecto (ancho / alto) dado. */
function fovPara(aspecto) {
  if (aspecto < 0.8) return FOV_RETRATO;
  const mitadHorizontal = THREE.MathUtils.degToRad(FOV_HORIZONTAL_MAX / 2);
  const topeVertical = THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(mitadHorizontal) / aspecto));
  return Math.min(FOV_APAISADO, topeVertical);
}

const $ = (id) => document.getElementById(id);

// Detección de dispositivo: un puntero "grueso" o pantalla táctil = celular
const ES_MOVIL = matchMedia('(pointer: coarse)').matches || navigator.maxTouchPoints > 0;
document.body.dataset.modo = ES_MOVIL ? 'movil' : 'escritorio';

/** Elige perfil: parámetro ?calidad= o automático según el dispositivo. */
function elegirPerfil() {
  const manual = parametros.get('calidad');
  if (manual && PERFILES[manual]) return manual;
  return ES_MOVIL ? 'medio' : 'alto';
}

function mostrarEstado(texto, esError = false) {
  const estado = $('estado');
  estado.textContent = texto;
  estado.classList.toggle('error', esError);
}

function hayWebGL() {
  try {
    const prueba = document.createElement('canvas');
    return !!(prueba.getContext('webgl2') || prueba.getContext('webgl'));
  } catch {
    return false;
  }
}

async function iniciar() {
  await cargarIdioma();
  aplicarTraducciones();
  document.querySelector('[data-instrucciones]').textContent =
    ES_MOVIL ? t('inicio.instrucciones_movil') : t('inicio.instrucciones_escritorio');
  document.querySelector('[data-ayuda]').textContent =
    ES_MOVIL ? t('hud.ayuda_movil') : t('hud.ayuda_escritorio');

  // Avisos previos a la carga
  if (!window.isSecureContext && !['localhost', '127.0.0.1'].includes(location.hostname)) {
    mostrarEstado(t('errores.sin_https'));
  }
  if (!hayWebGL()) {
    mostrarEstado(t('errores.sin_webgl'), true);
    return;
  }

  // Renderer: sRGB de salida y tone mapping neutro (decisión D-03)
  const perfil = PERFILES[elegirPerfil()];
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, perfil.pixelRatio));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = false;   // sin sombras en tiempo real (especificación)
  $('vista').appendChild(renderer.domElement);

  const escena = new THREE.Scene();
  escena.background = new THREE.Color(0x16171a);

  const camara = new THREE.PerspectiveCamera(FOV_APAISADO, window.innerWidth / window.innerHeight, 0.05, perfil.lejos);

  // Luces mínimas y sin sombras: la arquitectura provisional lo necesita para verse; el modelo real usará luz horneada.
  const hemisferio = new THREE.HemisphereLight(0xffffff, 0x444444, 1.6);
  escena.add(hemisferio);
  const sol = new THREE.DirectionalLight(0xffffff, 1.0);
  sol.position.set(3, 6, 2);
  escena.add(sol);

  // Carga de la sala con progreso
  $('btn-entrar').disabled = true;
  mostrarEstado(t('carga.cargando'));
  let datos;
  try {
    datos = await cargarSala(`./assets/models/${NOMBRE_SALA}`, (fraccion) => {
      const pct = Math.round(fraccion * 100);
      $('barra-progreso').style.width = `${pct}%`;
      mostrarEstado(t('carga.progreso', { pct }));
    });
  } catch (error) {
    console.error('[sala] Error al cargar:', error);
    mostrarEstado(t('errores.carga_sala'), true);
    return;
  }
  escena.add(datos.raiz);
  // Reflejos (D-49) y luz horneada de Blender (D-46). Con luz horneada, la luz de respaldo queda
  // tenue: solo ilumina lo que no se horneó (marcos, fichas, lámparas, rieles, exterior).
  crearEntorno(renderer, escena);
  const conLuz = await aplicarLuzHorneada(datos.raiz, './assets/models');
  if (conLuz > 0 && NOMBRE_SALA === 'sala.glb') {
    hemisferio.intensity = 0.45;
    sol.intensity = 0.25;
  }
  // Marcos, fichas, lámparas y textos curatoriales (D-37 a D-39). Sin obras.json usa textos de ejemplo.
  const presentacion = crearPresentacion(datos, await cargarContenido());
  crearMarcadoresParada(datos);
  // Prueba de exposición: ?poster=1 pone el poster de prueba en OBRA_01.
  // Es temporal y no registra nada en recorrido.json ni en obras.json.
  if (parametros.get('poster') === '1') {
    try {
      await presentacion.aplicarImagen('OBRA_01', './assets/obras/full/poster-prueba.png');
    } catch (error) {
      console.error('[prueba] No se pudo aplicar el poster:', error);
    }
  }
  $('barra-progreso').style.width = '100%';
  mostrarEstado(t('carga.lista'));
  $('btn-entrar').disabled = false;

  // Navegación (se activa al pulsar Entrar)
  const nav = new Navegacion({
    camara,
    lienzo: renderer.domElement,
    datos,
    movil: ES_MOVIL,
    joystick: $('joystick'),
    palo: $('joystick-palo'),
  });
  nav.irANodo(datos.spawn);
  // Tocar o hacer clic en una obra: sale del marco hacia el visitante; otra vez: vuelve (D-53)
  nav.obras = presentacion.tocables;
  nav.alTocarObra = (malla) => presentacion.destacar(malla, camara);
  nav.alSoltarObra = () => presentacion.devolver();
  nav.obraDestacada = () => presentacion.hayDestacada();

  // Depuración opcional
  const debug = ES_DEBUG ? crearDebug({ escena, datos, panel: $('debug-panel') }) : null;
  // Solo en depuración: deja inspeccionar al visitante desde la consola (window.__visor)
  if (ES_DEBUG) window.__visor = { nav, camara, datos };

  // Ajuste al cambiar el tamaño de la ventana (también al girar el celular).
  // El FOV depende del aspecto (ver fovPara).
  const ajustarCamara = () => {
    renderer.setSize(window.innerWidth, window.innerHeight);
    const aspecto = window.innerWidth / window.innerHeight;
    camara.aspect = aspecto;
    camara.fov = fovPara(aspecto);
    camara.updateProjectionMatrix();
  };
  ajustarCamara();
  window.addEventListener('resize', ajustarCamara);

  // Música ambiente (D-56): botón en el HUD y tecla M (con el ratón bloqueado no se puede pulsar el botón)
  const botonMusica = $('btn-musica');
  // Tres canciones intercaladas por sala (ambiente-1 en la sala 1 y 4, -2 en la 2 y 5, -3 en la 3)
  const PISTAS = [1, 2, 3].map((i) => `./assets/audio/ambiente-${i}.mp3`);
  const musica = crearMusica(PISTAS, (activa) => {
    botonMusica.textContent = t(activa ? 'musica.apagar' : 'musica.encender');
    botonMusica.setAttribute('aria-pressed', String(activa));
  }, () => { botonMusica.hidden = true; });
  botonMusica.textContent = t(musica.activa ? 'musica.apagar' : 'musica.encender');
  botonMusica.addEventListener('click', () => musica.alternar());
  window.addEventListener('keydown', (e) => {
    if ((e.key === 'm' || e.key === 'M') && !e.repeat && !$('hud').hidden) musica.alternar();
  });

  // Sala donde está el visitante: las ZONA_moduloN son empties en forma de caja (cubo de ±1
  // escalado), así que se prueba el punto de la cámara en el espacio local de cada una.
  datos.raiz.updateMatrixWorld(true);
  const zonas = [];
  datos.raiz.traverse((nodo) => {
    const m = /^ZONA_modulo(\d+)$/.exec(nodo.name);
    if (m) zonas.push({ n: Number(m[1]), inversa: nodo.matrixWorld.clone().invert() });
  });
  const puntoLocal = new THREE.Vector3(), posicionCamara = new THREE.Vector3();
  function salaDe(posicion) {
    for (const z of zonas) {
      puntoLocal.copy(posicion).applyMatrix4(z.inversa);
      if (Math.abs(puntoLocal.x) <= 1 && Math.abs(puntoLocal.y) <= 1 && Math.abs(puntoLocal.z) <= 1) return z.n;
    }
    return null;   // pasillo
  }
  let esperaSala = 0;
  if (ES_DEBUG) Object.assign(window.__visor, { musica, salaDe });

  // Entrar: oculta la pantalla de inicio y activa la navegación
  $('btn-entrar').addEventListener('click', () => {
    musica.iniciar();   // dentro del gesto del visitante: el navegador permite el audio
    $('pantalla-inicio').hidden = true;
    $('hud').hidden = false;
    nav.activo = true;
    if (!ES_MOVIL) {
      // El navegador puede rechazar el bloqueo del puntero (p. ej. sin gesto válido): la visita sigue con teclado
      Promise.resolve(renderer.domElement.requestPointerLock?.()).catch(() => {});
    }
    renderer.domElement.focus?.();
  });

  // Bucle de render (renderer.setAnimationLoop se usará también para WebXR en la fase 3)
  // Tiempo entre fotogramas calculado a mano (THREE.Clock está obsoleto en esta versión)
  let ultimoInstante = performance.now();
  renderer.setAnimationLoop(() => {
    const ahora = performance.now();
    const dt = (ahora - ultimoInstante) / 1000;
    ultimoInstante = ahora;
    nav.update(dt);
    presentacion.actualizar(dt);
    // Cuatro veces por segundo basta para saber en qué sala está el visitante
    esperaSala -= dt;
    if (esperaSala <= 0) {
      esperaSala = 0.25;
      // Fuera de toda sala (pasillos) la música calla: cada sala solo se oye dentro de ella
      musica.irASala(salaDe(camara.getWorldPosition(posicionCamara)));
    }
    renderer.render(escena, camara);
    debug?.actualizar(renderer);
  });
}

iniciar().catch((error) => {
  console.error('[visor] Error inesperado:', error);
  mostrarEstado(t('errores.carga_sala'), true);
});
