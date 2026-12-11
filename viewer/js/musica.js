// Música de las salas (D-56).
//
// Cada sala tiene su canción y solo suena dentro de ella: la sala N usa la canción
// (N - 1) % total (con 3 canciones: sala 1 → 1, 2 → 2, 3 → 3, 4 → 1, 5 → 2). En los pasillos
// (fuera de toda ZONA_) no suena nada, y dos canciones nunca se oyen a la vez: al cambiar de
// sala, la anterior termina de apagarse antes de que entre la nueva.
//
// Se oye clara, sin filtros, a un volumen que deja apreciarla sin tapar la visita, en bucle y
// con fundidos cortos de entrada y salida. Al volver a una sala, su canción sigue donde iba.
//
// Los navegadores no dejan sonar audio sin un gesto del visitante: arranca al pulsar "Entrar".
// Se pausa cuando la pestaña queda oculta y recuerda (solo en este navegador) si se silenció.
// Las canciones no se publican (derechos de autor): si falta un archivo, esa sala queda en
// silencio; si faltan todos, el botón se oculta.

const VOLUMEN = 0.6;           // ganancia dentro de la sala, 0 a 1
const ENTRADA_S = 2;           // fundido al entrar a una sala
const SALIDA_S = 1.2;          // fundido al salir: corto, para que no se cuele en el pasillo
const CLAVE = 'musica-silenciada';

function leerSilencio() {
  try { return localStorage.getItem(CLAVE) === '1'; } catch { return false; }
}
function guardarSilencio(valor) {
  try { localStorage.setItem(CLAVE, valor ? '1' : '0'); } catch { /* sin almacenamiento: no pasa nada */ }
}

/**
 * @param {string[]} urls  canciones, en el orden en que se reparten por las salas
 * @param {(activa: boolean) => void} [alCambiar]  para actualizar el botón
 * @param {() => void} [alFaltar]  si no existe ninguna de las canciones
 */
export function crearMusica(urls, alCambiar = () => {}, alFaltar = () => {}) {
  let ctx = null;
  let silenciada = leerSilencio();
  let iniciada = false;
  let actual = null;           // canción de la sala donde está el visitante (null: pasillo)
  let sonando = null;          // canción que está sonando o apagándose
  let entrada = 0;             // temporizador: la nueva canción espera a que la anterior se apague
  let faltantes = 0;

  // Un canal por canción: elemento <audio> + ganancia (el grafo se arma al iniciar)
  const canales = urls.map((url) => {
    const audio = new Audio();
    audio.src = url;
    audio.loop = true;
    audio.preload = 'none';    // no descarga nada hasta que hace falta
    const canal = { audio, ganancia: null, falta: false, pausa: 0 };
    audio.addEventListener('error', () => {
      if (canal.falta) return;
      canal.falta = true;
      console.info('[música] Sin archivo:', url);
      if (++faltantes === canales.length) alFaltar();
    });
    return canal;
  });

  function montarGrafo() {
    const Contexto = window.AudioContext || window.webkitAudioContext;
    if (!Contexto) return;     // sin Web Audio: se usa el volumen del elemento, sin fundidos
    ctx = new Contexto();
    for (const canal of canales) {
      canal.ganancia = ctx.createGain();
      canal.ganancia.gain.value = 0;
      ctx.createMediaElementSource(canal.audio).connect(canal.ganancia).connect(ctx.destination);
    }
  }

  function fundir(canal, destino, segundos) {
    if (ctx && canal.ganancia) {
      const g = canal.ganancia.gain, ahora = ctx.currentTime;
      g.cancelScheduledValues(ahora);
      g.setValueAtTime(g.value, ahora);
      g.linearRampToValueAtTime(destino, ahora + segundos);
    } else {
      canal.audio.volume = destino;
    }
  }

  async function encender(i) {
    const canal = canales[i];
    if (canal.falta) return;
    clearTimeout(canal.pausa);
    sonando = i;
    try {
      // Sin await: resume() queda pendiente si el navegador no reconoce el gesto, y no debe frenar play()
      ctx?.resume().catch(() => {});
      await canal.audio.play();
      fundir(canal, VOLUMEN, ENTRADA_S);
    } catch (error) {
      if (!canal.audio.error) console.warn('[música] No se pudo reproducir:', error);
    }
  }

  function apagar(i) {
    const canal = canales[i];
    fundir(canal, 0, SALIDA_S);
    // Pausa al terminar el fundido para no gastar batería (la canción retoma donde iba)
    clearTimeout(canal.pausa);
    canal.pausa = setTimeout(() => canal.audio.pause(), SALIDA_S * 1000 + 50);
  }

  /** Deja sonar solo la canción que corresponde ahora (o ninguna). */
  function sincronizar() {
    clearTimeout(entrada);
    const deseada = iniciada && !silenciada && !document.hidden ? actual : null;
    if (deseada === sonando) {
      if (deseada !== null) encender(deseada);   // por si se estaba apagando: vuelve a subir
      return;
    }
    const habia = sonando;
    if (habia !== null) { apagar(habia); sonando = null; }
    if (deseada === null) return;
    // Nunca dos canciones a la vez: la nueva entra cuando la anterior ya se apagó
    if (habia === null) encender(deseada);
    else entrada = setTimeout(() => encender(deseada), SALIDA_S * 1000);
  }

  document.addEventListener('visibilitychange', sincronizar);

  return {
    /** Llamar dentro del gesto del visitante (clic en "Entrar"). */
    iniciar() {
      if (iniciada || !canales.length) return;
      iniciada = true;
      // Con preload 'none' solo falla la canción que se intenta sonar; para ocultar el botón en el
      // sitio publicado (sin canciones) se pregunta por todas con HEAD, que no descarga el audio.
      for (const canal of canales) {
        fetch(canal.audio.src, { method: 'HEAD' })
          .then((r) => { if (!r.ok) canal.audio.dispatchEvent(new Event('error')); })
          .catch(() => {});
      }
      montarGrafo();
      sincronizar();
      alCambiar(!silenciada);
    },
    /** Sala donde está el visitante (1, 2, …) o null si está en un pasillo. */
    irASala(n) {
      if (!canales.length) return;
      const siguiente = n ? (n - 1) % canales.length : null;
      if (siguiente === actual) return;
      actual = siguiente;
      sincronizar();
    },
    alternar() {
      silenciada = !silenciada;
      guardarSilencio(silenciada);
      sincronizar();
      alCambiar(!silenciada);
    },
    get activa() { return !silenciada; },
    /** Para depuración: canción de la sala actual y cuáles se están reproduciendo. */
    get estado() { return { actual, sonando: canales.map((c) => !c.audio.paused) }; },
  };
}
