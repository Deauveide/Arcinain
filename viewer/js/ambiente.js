// Luz horneada y reflejos de la sala (D-46, D-49).
//
// La luz la calcula Blender (tools/blender/materiales-y-luz.py) y la guarda en sala-luz.webp, junto a
// sala.glb. Aquí se aplica como lightMap a cada malla que trae segundo juego de UV (TEXCOORD_1 → uv1):
// muros, piso, techo, bancas, tótems. El resto (rieles, exterior, tragaluz, marcos, fichas, lámparas)
// sigue con la luz de respaldo y el mapa de entorno. Si el archivo no existe, no pasa nada (regla 11).

import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export const AJUSTES_AMBIENTE = {
  // Cycles guarda la luz en unidades de Blender; este factor la lleva al rango que muestra
  // NeutralToneMapping sin quemar el piso bajo el tragaluz. Se ajusta mirando la sala.
  EXPOSICION_LUZ: 0.22,
  ENTORNO: 0.35,              // reflejos en metal, barniz y piso
  ENTORNO_EN_HORNEADO: 0.12,  // en superficies con luz horneada el entorno solo aporta brillo, no luz
};

/** Mapa de entorno suave para los reflejos (sin luces dinámicas). */
export function crearEntorno(renderer, escena) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  escena.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  escena.environmentIntensity = AJUSTES_AMBIENTE.ENTORNO;
  pmrem.dispose();
}

/**
 * Aplica sala-luz.webp a la sala. Devuelve cuántas mallas la recibieron (0 si no hay luz horneada).
 * @param {THREE.Object3D} raiz   escena del GLB
 * @param {string} carpeta        carpeta de sala.glb (p. ej. './assets/models')
 */
export async function aplicarLuzHorneada(raiz, carpeta) {
  let info;
  try {
    const respuesta = await fetch(`${carpeta}/sala-luz.json`);
    if (!respuesta.ok) return 0;
    info = await respuesta.json();
  } catch {
    return 0;
  }
  const textura = await new THREE.TextureLoader().loadAsync(`${carpeta}/${info.archivo}`);
  textura.colorSpace = THREE.SRGBColorSpace;   // guardada en sRGB para tener más precisión en las sombras
  textura.flipY = false;                       // mismo criterio que las texturas de glTF
  textura.channel = info.canal_uv ?? 1;
  // Cycles hornea la irradiancia; three.js divide por π en la difusa de Lambert: se compensa
  const intensidad = info.intensidad * Math.PI * AJUSTES_AMBIENTE.EXPOSICION_LUZ;
  let mallas = 0;
  raiz.traverse((objeto) => {
    if (!objeto.isMesh || !objeto.geometry.getAttribute('uv1')) return;
    for (const material of Array.isArray(objeto.material) ? objeto.material : [objeto.material]) {
      material.lightMap = textura;
      material.lightMapIntensity = intensidad;
      material.envMapIntensity = AJUSTES_AMBIENTE.ENTORNO_EN_HORNEADO;
      material.needsUpdate = true;
    }
    mallas++;
  });
  return mallas;
}
