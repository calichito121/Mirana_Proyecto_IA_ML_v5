# Pagos y miraIA

## Cómo se paga (Yape o transferencia)
El sistema **no puede ver el dinero** que entra a tu Yape o a tu cuenta. Por eso el pago se **verifica a mano**:

1. La paciente reserva y ve **cuánto debe pagar** (adelanto, pago completo o saldo). El monto lo calcula el servidor.
2. Elige **Yape** (escanea el QR) o **transferencia** (banco, tipo de cuenta, N.° de cuenta y titular) y paga desde su app.
3. Escribe el **número de operación** de su comprobante y pulsa «Ya pagué». El pago queda **«en verificación»** y el horario se mantiene reservado 24 horas.
4. La obstetra entra a **Pagos e ingresos → Pagos por verificar**, compara la operación con su Yape o su banca y pulsa **Aprobar** (la cita queda **confirmada**) o **Rechazar** con un motivo (la paciente tiene 2 horas para corregir el código).

Reglas de seguridad: un número de operación **no puede usarse dos veces**; la paciente **no puede aprobar su propio pago**; no se piden ni se guardan datos de tarjeta; el comprobante interno no reemplaza la boleta o factura electrónica (SUNAT).

## Cancelaciones y devoluciones
Con 24 horas o más de anticipación se devuelve lo pagado; con menos, el consultorio retiene el adelanto. Si cancela el propio consultorio, la devolución es total. **La devolución del dinero es manual** (por el mismo medio de pago): el sistema registra cuánto debe devolverse.

## Qué configurar
- **Precios de los servicios:** Panel → Servicios. Los precios que trae el sistema son **de ejemplo**: cámbialos antes de publicar.
- **Cuenta bancaria:** por defecto Interbank (ahorros). Se puede cambiar sin tocar código con los Secrets `MIRANA_CUENTA_BANCO`, `MIRANA_CUENTA_NUMERO`, `MIRANA_CUENTA_TITULAR` y, si quieres mostrar el CCI, `MIRANA_CUENTA_CCI`. Solo la ven las pacientes con sesión iniciada, en la pantalla de pago.
- **QR de Yape:** reemplaza `assets/yape_qr.png` por otra imagen.
- **Dirección del consultorio:** Secret `MIRANA_DIRECCION`. **WhatsApp:** `MIRANA_WHATSAPP` (solo dígitos con código de país).

## miraIA
Es la asistente virtual con IA. Reserva, reprograma y cancela citas, informa precios, **guía el pago** (muestra cómo pagar y recibe el número de operación), consulta el estado de tus pagos y deriva a la obstetra lo sensible. Detecta signos de alarma con prioridad absoluta, **no diagnostica ni receta** y **oculta cualquier número de tarjeta** que alguien escriba por error en el chat.

## Modelo de riesgo de inasistencia
Estima la probabilidad de que una paciente no asista y ajusta el **adelanto exigido** (de 0 % a 50 %); una paciente de riesgo bajo puede elegir pagar en el consultorio. Se entrena con datos sintéticos (`ml/inasistencia.py`).
