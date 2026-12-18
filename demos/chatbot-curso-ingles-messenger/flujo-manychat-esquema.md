# Chatbot de ventas en ManyChat · Facebook Messenger · Curso de Inglés (esquema de ejemplo)

Datos de ejemplo: nombre del curso, precio, garantía y contenidos se sustituyen por la información real.

## 1. Disparadores de entrada
- Botón "Enviar mensaje" de la página de Facebook
- Palabras clave en Messenger: hola, info, información, precio, curso, inglés
- Comentarios en publicaciones con palabra clave (opcional) → respuesta privada
- Anuncios de clic a Messenger (opcional)

## 2. Bloques del flujo
1. **Bienvenida**: saludo + pedir nombre → guardar en campo personalizado `nombre`.
2. **Menú principal** (botones rápidos): Qué incluye · Nivel · Duración · Precio · Otra pregunta.
3. **Preguntas frecuentes**: respuestas por botón y por palabras clave (más de 20 intenciones, ver JSON).
   - Cada respuesta suma +1 al campo `preguntas_respondidas`.
4. **Calificación**: "¿Cuál es tu nivel actual?" (Desde cero / Básico / Intermedio) → etiqueta `nivel_*`;
   "¿Para qué quieres aprender inglés?" (Trabajo / Viajes / Estudios / Personal) → etiqueta `objetivo_*`.
5. **Condición de paso a la venta**:
   - si `preguntas_respondidas` ≥ 3 → bloque Oferta
   - o si la intención es precio / comprar / inscripción → bloque Oferta
6. **Oferta**: tarjeta con beneficios, precio (ejemplo), botón URL **Comprar en Hotmart** → [ENLACE DE PAGO HOTMART - EJEMPLO], botón "Tengo otra duda".
   - Acción: etiqueta `vio_oferta`, evento para medir clics.
7. **Objeciones**: precio, tiempo, "lo voy a pensar", nivel → respuesta + volver a la oferta.
8. **Seguimiento**:
   - +3 h sin clic en checkout → recordatorio (dentro de la ventana de 24 h)
   - +20 h → último recordatorio con garantía (dentro de la ventana de 24 h)
   - Fuera de 24 h: solo mediante mensajes permitidos por Meta (suscripción / etiquetas de mensaje aprobadas).
9. **Atención humana**: palabra "asesor" o 2 mensajes no reconocidos → etiqueta `requiere_humano`, notificación y respuesta manual por escrito en la bandeja de ManyChat.
10. **Post-compra** (opcional): si Hotmart notifica la compra (webhook/integración), etiqueta `comprador` y mensaje de bienvenida con instrucciones de acceso.

## 3. Etiquetas y campos
- Etiquetas: `lead_nuevo`, `nivel_cero`, `nivel_basico`, `nivel_intermedio`, `vio_oferta`, `clic_checkout`, `comprador`, `requiere_humano`
- Campos: `nombre`, `preguntas_respondidas`, `ultima_intencion`

## 4. Pruebas antes de publicar
- Recorrer cada botón y palabra clave con la vista previa de ManyChat
- Comprobar el paso a la oferta tras 3 preguntas y al preguntar el precio
- Verificar el enlace de Hotmart y la ventana de 24 h de los seguimientos
- Probar en móvil

## 5. Entrega (3 días)
- Día 1: textos de preguntas frecuentes y estructura del flujo
- Día 2: construcción en ManyChat, etiquetas, oferta con enlace de Hotmart, seguimientos
- Día 3: pruebas, ajustes con tus comentarios por escrito y guía de uso
