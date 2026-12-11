# Análisis de imagen — busto (protocolo img2threejs, 8 capas)

Referencias: `busto/IMG_20261123_195452.jpg` (frente), `..195503` (perfil derecho del busto, cara hacia la derecha de la foto), `..195510` (perfil izquierdo, desde arriba-delante, perspectiva fuerte), `..195519` (espalda). Fotos de celular 3072×4080, luz interior difusa con reflejos especulares.

## 1. Identificación
- Tipo: busto retrato (escultura), hombre adulto joven, de cabeza a medio pecho, sobre base integrada en forma de cuello estrangulado. Clase: escultura figurativa. `primaryDomain`: character (retrato) sobre un objeto estático (hybrid en la práctica: no se anima).
- Confianza 0.95.

## 2. Forma y silueta
- Simetría bilateral aproximada (cabeza levemente girada/inclinada a su derecha en la foto de frente).
- Primitivas: cabeza ≈ elipsoide alargado (más profundo que ancho sin orejas), cuello ≈ cilindro inclinado hacia delante, torso-hombros ≈ elipsoide aplastado muy ancho (hombros truncados en muñones redondeados), base ≈ hiperboloide (cintura estrecha que se abre a una peana ovalada).
- Proporciones (en altura total H): cabeza coronilla–mentón ≈ 0.35 H; ancho de hombros ≈ 0.68 H; base ≈ 0.38 H de ancho; profundidad máxima (muñones) ≈ 0.42 H.

## 3. Macro → meso → micro
- Macro: cabeza · cuello · torso con camisa · peana.
- Meso: cabeza → cráneo con pelo, cara, orejas (2); torso → cuello de camisa (banda posterior), solapas en V (2), abertura en V del pecho, muñones de hombro (2); peana → cintura, plinto.
- Micro: ojos (párpados, globo, iris pintado claro), cejas, nariz (puente, punta, aletas), labios (superior, inferior, comisuras), surcos nasogenianos, mentón; mechones del pelo peinado hacia atrás con raya alta a la izquierda del busto; grietas (mentón→cuello→pecho, hombro izquierdo con un hueco).

## 4. Relaciones espaciales
- <cabeza, attached-to, cuello> (fusión continua); <cuello, embedded-in, cuello de camisa>; <solapas, overlap, pecho> (placas en relieve ~6 mm); <torso, attached-to, peana> por una cintura continua; <orejas, attached-to, laterales del cráneo> a la altura entre ceja y base de la nariz.
- Todo es una sola pieza continua (moldeado): no hay piezas flotantes.

## 5. Materiales (PBR)
- Una sola sustancia: yeso/resina con pátina imitación bronce. Observación: brillos especulares nítidos en frente, nariz y hombros → roughness baja-media (≈0.35–0.5). Inferencia: no es metal real (desconchados blancos en grietas) → metalness efectiva moderada (≈0.5–0.75 para imitar bronce pintado).
- Relieve: superficie lisa en cara y camisa; textura de surcos en el pelo; grietas y desconchados.

## 6. Color y acabado
- Base: marrón-cobre de valor medio, saturación media (≈ #8a5a30), más oscuro (≈ #3a2010) en huecos y en la espalda/peana; más claro dorado en planos frontales.
- Acabado: satinado metálico con pátina irregular (manchas oscuras). Por pedido del usuario el color será **procedural**, sin proyectar las fotos.

## 7. Rasgos de identidad
- Perfil: nariz recta y prominente, frente inclinada, mentón definido, cabeza adelantada respecto del pecho.
- Ojos claros pintados (no se reproducen en color: material único).
- Pelo corto peinado hacia atrás con volumen en la coronilla.
- Camisa con cuello de puntas largas y solapas en V muy marcadas.
- Grietas: vertical del mentón al pecho; hueco en el hombro izquierdo.

## 8. Incertidumbre
- Tamaño real no medido: se fija 64 cm (tamaño natural, pedido del usuario).
- La foto de perfil izquierdo tiene perspectiva fuerte (cámara cerca y alta): poco fiable para medidas.
- La parte inferior de los hombros y el plinto no se ven bien (sombra, mesa).
- La foto de frente se tomó desde arriba: los rasgos caen ~2 % de H más abajo que en el perfil.
