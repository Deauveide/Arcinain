// Navegación de escritorio y celular.
//   Escritorio: WASD o flechas para moverse; Q/E o flechas izquierda/derecha para girar;
//               ratón con puntero bloqueado para mirar.
//   Celular:    joystick virtual (izquierda) para moverse; arrastrar (derecha) para mirar;
//               tocar el piso o una parada para ir allí.
//   Ambos:      tocar o hacer clic en una obra (o su ficha) acerca la cámara hasta encuadrarla de frente con su
//               ficha; tocarla otra vez devuelve al visitante a donde estaba (D-53).
// El movimiento se comprueba contra los triángulos de COL_* (colisiones.js), con deslizamiento.

import * as THREE from 'three';
import { guinadaDeDireccion, direccionDeMirada } from './scene.js';
import { mover } from './colisiones.js';

const VELOCIDAD = 2.2;          // m/s al caminar
const VELOCIDAD_CORRER = 3.4;   // m/s con Mayús
const GIRO_TECLADO = 1.8;       // rad/s
const RADIO_CUERPO = 0.28;      // m: distancia mínima a una pared
const ALTURA_OJOS = 1.6;        // m sobre el piso
const ALTURA_CUERPO = 1.7;      // m: rango vertical que bloquea paredes
const SENSIBILIDAD_RATON = 0.0022;
const SENSIBILIDAD_TACTIL = 0.005;
const LIMITE_PITCH = 1.35;      // rad: no mirar del todo hacia arriba o abajo
const RADIO_JOYSTICK = 60;      // px
const DURACION_VUELO = 0.9;     // s, acercarse a una obra o volver
const MARGEN_ENCUADRE = 1.25;   // la obra y su ficha ocupan el 80 % de la vista
const DISTANCIA_MINIMA = 0.8;   // m, nunca más cerca del muro que esto
const MOVIMIENTO_REDUCIDO = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
const suavizar = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);   // aceleración y frenado

export class Navegacion {
  /**
   * @param {object} opciones
   * @param {THREE.PerspectiveCamera} opciones.camara
   * @param {HTMLElement} opciones.lienzo Elemento canvas donde se captura el puntero.
   * @param {object} opciones.datos Resultado de cargarSala() más marcadoresParada.
   * @param {boolean} opciones.movil Modo celular (joystick y toques).
   * @param {HTMLElement} [opciones.joystick] Base visual del joystick.
   * @param {HTMLElement} [opciones.palo] Palo visual del joystick.
   */
  constructor({ camara, lienzo, datos, movil, joystick, palo }) {
    this.camara = camara;
    this.lienzo = lienzo;
    this.datos = datos;
    this.movil = movil;
    this.joystickDom = joystick;
    this.paloDom = palo;

    this.posicion = new THREE.Vector3();
    this.yaw = 0;
    this.pitch = 0;
    this.suelo = 0;
    this.activo = false;

    this.teclas = new Set();
    this.joy = { x: 0, y: 0, id: null, origenX: 0, origenY: 0 };
    this.mirada = { id: null, ultimoX: 0, ultimoY: 0, desplazamiento: 0, inicio: 0 };

    this.rayo = new THREE.Raycaster();
    this.obras = [];          // mallas de las obras (presentacion.tocables)
    // Si se asignan (main.js), tocar una obra la hace salir del marco en vez de mover la cámara (D-53)
    this.alTocarObra = null;
    this.alSoltarObra = null;
    this.obraDestacada = () => false;
    this.vuelo = null;        // traslado suave en curso
    this.obraActual = null;   // obra a la que nos acercamos
    this.retorno = null;      // dónde estaba el visitante antes de acercarse
    // Arquitectura: tapa las obras de otras salas al apuntar a través de un muro
    this.oclusores = [];
    datos.raiz.traverse((o) => { if (o.isMesh && /^(ARQ|PISO)_/.test(o.name)) this.oclusores.push(o); });
    this._vincularEventos();
  }

  // ------------------------------------------------------------ API pública

  /** Coloca al visitante en una posición y orientación (horizontal). */
  colocar(x, z, yaw) {
    this.posicion.set(x, 0, z);
    this.yaw = yaw;
    this.pitch = 0;
    this.suelo = this._sueloEn(x, z);
    this.posicion.y = this.suelo;
    this._aplicarCamara();
  }

  /** Se va a un nodo PARADA_xx o SPAWN del GLB, mirando en su dirección. */
  irANodo(nodo) {
    const pos = nodo.getWorldPosition(new THREE.Vector3());
    const dir = direccionDeMirada(nodo);
    this.colocar(pos.x, pos.z, guinadaDeDireccion(dir.x, dir.z));
  }

  /** Acerca la cámara a una obra (malla de presentacion.tocables), o vuelve si ya estaba frente a ella. */
  acercarseA(malla) {
    if (this.obraActual === malla && this.retorno) {
      const r = this.retorno;
      this.obraActual = null;
      this.retorno = null;
      this._volar(r.x, r.z, r.yaw, r.pitch);
      return;
    }
    const e = malla.userData.encuadre();
    // Lo que debe caber en la vista: la obra con su marco y, a la izquierda, la ficha
    const anchoVista = (e.ancho + e.ficha) * MARGEN_ENCUADRE;
    const altoVista = e.alto * MARGEN_ENCUADRE;
    const tanV = Math.tan(THREE.MathUtils.degToRad(this.camara.fov) / 2);
    const distancia = Math.max(DISTANCIA_MINIMA, altoVista / 2 / tanV, anchoVista / 2 / (tanV * this.camara.aspect));
    const centro = e.centro.clone().addScaledVector(e.derecha, -e.ficha / 2);   // incluye la ficha
    const destino = centro.clone().addScaledVector(e.frente, distancia);
    const yaw = guinadaDeDireccion(-e.frente.x, -e.frente.z);
    const pitch = Math.atan2(centro.y - (this._sueloEn(destino.x, destino.z) + ALTURA_OJOS), distancia);
    if (!this.obraActual) this.retorno = { x: this.posicion.x, z: this.posicion.z, yaw: this.yaw, pitch: this.pitch };
    this.obraActual = malla;
    this._volar(destino.x, destino.z, yaw, pitch);
  }

  /** Se mueve cada fotograma. dt en segundos. */
  update(dt) {
    if (!this.activo) return;
    const paso = Math.min(dt, 0.05);   // evita saltos grandes si la pestaña se pausó
    if (this.vuelo) {
      // Caminar o mover el joystick cancela el traslado y deja al visitante donde va
      const quiereMoverse = this.joy.id !== null || ['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowDown'].some((k) => this.teclas.has(k));
      if (quiereMoverse) {
        this.vuelo = null;
        this.obraActual = null;
        this.retorno = null;
      } else {
        this._avanzarVuelo(paso);
        return;
      }
    }

    // Giro por teclado
    if (this.teclas.has('KeyQ') || this.teclas.has('ArrowLeft')) this.yaw += GIRO_TECLADO * paso;
    if (this.teclas.has('KeyE') || this.teclas.has('ArrowRight')) this.yaw -= GIRO_TECLADO * paso;

    // Intención de movimiento: adelante/atrás (az) y lateral (ax)
    let az = 0;
    let ax = 0;
    if (this.teclas.has('KeyW') || this.teclas.has('ArrowUp')) az += 1;
    if (this.teclas.has('KeyS') || this.teclas.has('ArrowDown')) az -= 1;
    if (this.teclas.has('KeyD')) ax += 1;
    if (this.teclas.has('KeyA')) ax -= 1;
    // Joystick (celular): y hacia arriba es adelante
    az += -this.joy.y;
    ax += this.joy.x;

    const longitud = Math.hypot(ax, az);
    if (longitud > 1) {
      ax /= longitud;
      az /= longitud;
    }
    if (longitud > 0.001) {
      if (this.obraDestacada()) this.alSoltarObra?.();   // caminar devuelve la obra a su marco
      this.obraActual = null;   // caminó: la próxima vez la obra vuelve a acercarse
      this.retorno = null;
      const velocidad = this.teclas.has('ShiftLeft') || this.teclas.has('ShiftRight') ? VELOCIDAD_CORRER : VELOCIDAD;
      // Ejes horizontales de la vista: adelante = (-sen yaw, -cos yaw), derecha = (cos yaw, -sen yaw)
      const seno = Math.sin(this.yaw);
      const coseno = Math.cos(this.yaw);
      const dx = (-seno * az + coseno * ax) * velocidad * paso;
      const dz = (-coseno * az - seno * ax) * velocidad * paso;

      // Colisión contra los triángulos de COL_*, con deslizamiento a lo largo de las paredes
      const [nx, nz] = mover(
        this.datos.triangulosColision, this.posicion.x, this.posicion.z, dx, dz,
        RADIO_CUERPO, this.suelo + 0.1, this.suelo + ALTURA_CUERPO,
      );
      this.posicion.x = nx;
      this.posicion.z = nz;
    }

    this.suelo = this._sueloEn(this.posicion.x, this.posicion.z);
    this._aplicarCamara();
  }

  // ------------------------------------------------------------ internos

  /** Traslado suave (o instantáneo con prefers-reduced-motion) a una posición y mirada. */
  _volar(x, z, yaw, pitch) {
    if (MOVIMIENTO_REDUCIDO) {
      this.colocar(x, z, yaw);
      this.pitch = pitch;
      this._aplicarCamara();
      return;
    }
    // Giro por el camino más corto
    let dYaw = (yaw - this.yaw) % (2 * Math.PI);
    if (dYaw > Math.PI) dYaw -= 2 * Math.PI;
    if (dYaw < -Math.PI) dYaw += 2 * Math.PI;
    this.vuelo = { t: 0, x0: this.posicion.x, z0: this.posicion.z, yaw0: this.yaw, pitch0: this.pitch, x, z, dYaw, pitch };
  }

  _avanzarVuelo(paso) {
    const v = this.vuelo;
    v.t = Math.min(1, v.t + paso / DURACION_VUELO);
    const k = suavizar(v.t);
    this.posicion.x = v.x0 + (v.x - v.x0) * k;
    this.posicion.z = v.z0 + (v.z - v.z0) * k;
    this.yaw = v.yaw0 + v.dYaw * k;
    this.pitch = v.pitch0 + (v.pitch - v.pitch0) * k;
    this.suelo = this._sueloEn(this.posicion.x, this.posicion.z);
    this._aplicarCamara();
    if (v.t >= 1) this.vuelo = null;
  }

  _tocarObra(obra) {
    if (this.alTocarObra) this.alTocarObra(obra);
    else this.acercarseA(obra);
  }

  /** Obra bajo un punto de la pantalla (coordenadas normalizadas), si no la tapa un muro. */
  _obraEn(ndc) {
    if (this.obras.length === 0) return null;
    this.rayo.setFromCamera(ndc, this.camara);
    const impacto = this.rayo.intersectObjects([...this.obras, ...this.oclusores], false)[0];
    return impacto && this.obras.includes(impacto.object) ? impacto.object : null;
  }

  _aplicarCamara() {
    this.pitch = THREE.MathUtils.clamp(this.pitch, -LIMITE_PITCH, LIMITE_PITCH);
    this.posicion.y = this.suelo;
    this.camara.position.set(this.posicion.x, this.suelo + ALTURA_OJOS, this.posicion.z);
    this.camara.quaternion.setFromEuler(new THREE.Euler(this.pitch, this.yaw, 0, 'YXZ'));
  }

  /** Altura del piso bajo (x, z), buscando hacia abajo entre las mallas PISO_*. */
  _sueloEn(x, z) {
    if (this.datos.pisos.length === 0) return this.suelo;
    this.rayo.set(new THREE.Vector3(x, 10, z), new THREE.Vector3(0, -1, 0));
    const impactos = this.rayo.intersectObjects(this.datos.pisos, false);
    return impactos.length > 0 ? impactos[0].point.y : this.suelo;
  }

  _vincularEventos() {
    window.addEventListener('keydown', (e) => {
      if (!this.activo) return;
      this.teclas.add(e.code);
      if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Space'].includes(e.code)) e.preventDefault();
    });
    window.addEventListener('keyup', (e) => this.teclas.delete(e.code));
    window.addEventListener('blur', () => this.teclas.clear());

    if (this.movil) {
      this._vincularTactil();
    } else {
      this._vincularRaton();
    }
  }

  _vincularRaton() {
    // Clic en el lienzo bloquea el puntero para mirar libremente
    // Clic en una obra: acercarse (con el puntero bloqueado se apunta con el centro de la vista).
    // Clic en otro lugar: bloquea el puntero para mirar libremente
    this.lienzo.addEventListener('click', (e) => {
      if (!this.activo) return;
      const bloqueado = document.pointerLockElement === this.lienzo;
      const ndc = bloqueado ? new THREE.Vector2(0, 0)
        : new THREE.Vector2((e.clientX / window.innerWidth) * 2 - 1, -(e.clientY / window.innerHeight) * 2 + 1);
      if (this.obraDestacada()) {
        this.alSoltarObra?.();
        return;
      }
      const obra = this._obraEn(ndc);
      if (obra) {
        this._tocarObra(obra);
      } else if (!bloqueado) {
        Promise.resolve(this.lienzo.requestPointerLock?.()).catch(() => {});
      }
    });
    document.addEventListener('mousemove', (e) => {
      if (!this.activo || document.pointerLockElement !== this.lienzo) return;
      this.yaw -= e.movementX * SENSIBILIDAD_RATON;
      this.pitch -= e.movementY * SENSIBILIDAD_RATON;
      this._aplicarCamara();
    });
  }

  _vincularTactil() {
    const L = this.lienzo;
    L.addEventListener('pointerdown', (e) => {
      if (!this.activo) return;
      const mitadX = window.innerWidth * 0.45;
      const enJoystick = e.clientX < mitadX && e.clientY > window.innerHeight * 0.35;
      if (enJoystick && this.joy.id === null) {
        this.joy.id = e.pointerId;
        this.joy.origenX = e.clientX;
        this.joy.origenY = e.clientY;
        this._mostrarJoystick(e.clientX, e.clientY);
      } else if (this.mirada.id === null) {
        this.mirada.id = e.pointerId;
        this.mirada.ultimoX = e.clientX;
        this.mirada.ultimoY = e.clientY;
        this.mirada.desplazamiento = 0;
        this.mirada.inicio = performance.now();
      }
      // Captura del puntero: evita perder el arrastre si el dedo sale del lienzo (si falla, no es grave)
      try { L.setPointerCapture(e.pointerId); } catch { /* puntero no válido, p. ej. evento sintético */ }
    });

    L.addEventListener('pointermove', (e) => {
      if (e.pointerId === this.joy.id) {
        let dx = e.clientX - this.joy.origenX;
        let dy = e.clientY - this.joy.origenY;
        const distancia = Math.hypot(dx, dy);
        if (distancia > RADIO_JOYSTICK) {
          dx = (dx / distancia) * RADIO_JOYSTICK;
          dy = (dy / distancia) * RADIO_JOYSTICK;
        }
        this.joy.x = dx / RADIO_JOYSTICK;
        this.joy.y = dy / RADIO_JOYSTICK;
        if (this.paloDom) {
          this.paloDom.style.transform = `translate(${dx}px, ${dy}px)`;
        }
      } else if (e.pointerId === this.mirada.id && this.activo) {
        const dx = e.clientX - this.mirada.ultimoX;
        const dy = e.clientY - this.mirada.ultimoY;
        this.mirada.ultimoX = e.clientX;
        this.mirada.ultimoY = e.clientY;
        this.mirada.desplazamiento += Math.abs(dx) + Math.abs(dy);
        this.yaw -= dx * SENSIBILIDAD_TACTIL;
        this.pitch -= dy * SENSIBILIDAD_TACTIL;
        this._aplicarCamara();
      }
    });

    const soltar = (e) => {
      if (e.pointerId === this.joy.id) {
        this.joy.id = null;
        this.joy.x = 0;
        this.joy.y = 0;
        this._ocultarJoystick();
      } else if (e.pointerId === this.mirada.id) {
        const duracion = performance.now() - this.mirada.inicio;
        // Un toque corto y casi sin arrastre = ir a ese punto
        if (this.mirada.desplazamiento < 10 && duracion < 350 && e.type === 'pointerup') {
          this._tocar(e.clientX, e.clientY);
        }
        this.mirada.id = null;
      }
    };
    L.addEventListener('pointerup', soltar);
    L.addEventListener('pointercancel', soltar);
  }

  /** Toque en pantalla: obra → acercarse; parada → ir a la parada; piso → ir al punto tocado. */
  _tocar(clientX, clientY) {
    const ndc = new THREE.Vector2(
      (clientX / window.innerWidth) * 2 - 1,
      -(clientY / window.innerHeight) * 2 + 1
    );
    if (this.obraDestacada()) {
      this.alSoltarObra?.();
      return;
    }
    const obra = this._obraEn(ndc);
    if (obra) {
      this._tocarObra(obra);
      return;
    }
    this.rayo.setFromCamera(ndc, this.camara);
    const objetivos = [...(this.datos.marcadoresParada ?? []), ...this.datos.pisos];
    const impactos = this.rayo.intersectObjects(objetivos, false);
    if (impactos.length === 0) return;

    const primero = impactos[0].object;
    this.obraActual = null;
    this.retorno = null;
    if (primero.userData.parada) {
      this.irANodo(this.datos.paradas.get(primero.userData.parada));
    } else {
      // Piso: nos paramos en el punto tocado, conservando la mirada actual
      const p = impactos[0].point;
      this.colocar(p.x, p.z, this.yaw);
    }
  }

  _mostrarJoystick(x, y) {
    if (!this.joystickDom) return;
    this.joystickDom.hidden = false;
    this.joystickDom.style.left = `${x}px`;
    this.joystickDom.style.top = `${y}px`;
    if (this.paloDom) this.paloDom.style.transform = 'translate(0px, 0px)';
  }

  _ocultarJoystick() {
    if (this.joystickDom) this.joystickDom.hidden = true;
  }
}
