// Música ambiente de las salas (D-56).
//
// Varias canciones que se intercalan por sala: la sala N usa la canción (N - 1) % total
// (con 3 canciones: sala 1 → 1, 2 → 2, 3 → 3, 4 → 1, 5 → 2). Al pasar de una sala a otra, la
// canción anterior se desvanece mientras entra la nueva. En los pasillos (fuera de toda ZONA_)
// sigue la de la última sala.
//
// Cada canción suena "de fondo": volumen bajo, agudos recortados (filtro pasabajos, como si
// llegara desde otra sala) y en bucle. Se procesa en el navegador con Web Audio, así los
// archivos no se tocan y cambiar una canción es solo reemplazar el archivo.
//
// Los navegadores no dejan sonar audio sin un gesto del visitante: arranca al pulsar "Entrar".
// Se pausa cuando la pestaña queda oculta y recuerda (solo en este navegador) si se silenció.
// Las canciones no se publican (derechos de autor): si falta un archivo, esa sala queda en
// silencio; si faltan todos, el botón se oculta.

const VOLUMEN = 0.22;          // ganancia final, 0 a 1
const CORTE_HZ = 2200;         // frecuencia del pasabajos: menos = más lejana
const FUNDIDO_S = 3;           // entrada, salida y cruce entre salas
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
  let actual = 0;              // índice de la canción de la sala donde está el visitante
  let faltantes = 0;

  // Un canal por canción: elemento <audio> + filtro + ganancia (el grafo se arma al iniciar)
  const canales = urls.map((url) => {
    const audio = new Audio();
    audio.src = url;
    audio.loop = true;
    audio.preload = 'none';    // no descarga nada hasta que hace falta
    const canal = { audio, ganancia: null, falta: false, temporizador: 0 };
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
    if (!Contexto) return;     // sin Web Audio: suenan tal cual, solo con el volumen del elemento
    ctx = new Contexto();
    for (const canal of canales) {
      const fuente = ctx.createMediaElementSource(canal.audio);
      const filtro = ctx.createBiquadFilter();
      filtro.type = 'lowpass';
      filtro.frequency.value = CORTE_HZ;
      filtro.Q.value = 0.5;
      canal.ganancia = ctx.createGain();
      canal.ganancia.gain.value = 0;
      fuente.connect(filtro).connect(canal.ganancia).connect(ctx.destination);
    }
  }

  function fundir(canal, destino) {
    if (ctx && canal.ganancia) {
      const g = canal.ganancia.gain, ahora = ctx.currentTime;
      g.cancelScheduledValues(ahora);
      g.setValueAtTime(g.value, ahora);
      g.linearRampToValueAtTime(destino, ahora + FUNDIDO_S);
    } else {
      canal.audio.volume = destino;
    }
  }

  async function sonar(canal) {
    if (canal.falta) return;
    clearTimeout(canal.temporizador);
    try {
      // Sin await: resume() queda pendiente si el navegador no reconoce el gesto, y no debe frenar play()
      ctx?.resume().catch(() => {});
      await canal.audio.play();
      fundir(canal, VOLUMEN);
    } catch (error) {
      if (!canal.audio.error) console.warn('[música] No se pudo reproducir:', error);
    }
  }

  function callar(canal) {
    fundir(canal, 0);
    // Pausa al terminar el fundido para no gastar batería (la canción retoma donde iba)
    clearTimeout(canal.temporizador);
    canal.temporizador = setTimeout(() => canal.audio.pause(), FUNDIDO_S * 1000);
  }

  const debeSonar = () => iniciada && !silenciada && !document.hidden;

  document.addEventListener('visibilitychange', () => {
    if (!iniciada || silenciada) return;
    if (document.hidden) callar(canales[actual]); else sonar(canales[actual]);
  });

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
      if (debeSonar()) sonar(canales[actual]);
      alCambiar(!silenciada);
    },
    /** El visitante entró a la sala n (1, 2, …): cruza a la canción que le toca. */
    irASala(n) {
      if (!canales.length) return;
      const siguiente = (n - 1) % canales.length;
      if (siguiente === actual) return;
      const anterior = canales[actual];
      actual = siguiente;
      if (!debeSonar()) return;
      callar(anterior);
      sonar(canales[actual]);
    },
    alternar() {
      silenciada = !silenciada;
      guardarSilencio(silenciada);
      if (iniciada) { if (silenciada) callar(canales[actual]); else sonar(canales[actual]); }
      alCambiar(!silenciada);
    },
    get activa() { return !silenciada; },
    /** Para depuración: índice de la canción que toca y cuáles se están reproduciendo. */
    get estado() { return { actual, sonando: canales.map((c) => !c.audio.paused) }; },
  };
}
