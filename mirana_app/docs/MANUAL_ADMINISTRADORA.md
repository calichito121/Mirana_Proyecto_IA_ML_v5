# Manual de la obstetra / administradora

Inicia sesión con tu correo y contraseña. El menú lateral muestra todas las secciones; el número de **alertas pendientes** aparece en rojo.

| Sección | Qué puedes hacer |
|---|---|
| **Dashboard** | Ver citas de hoy, pendientes por confirmar, pacientes activas, alertas pendientes y consultas al asistente. |
| **Pacientes** | Buscar, registrar, editar, desactivar/reactivar y ver el historial de citas de cada paciente. Al desactivar, la paciente ya no puede iniciar sesión ni reservar. |
| **Mensajes de pacientes** | Chat directo con cada paciente que tiene cuenta. Elige a la paciente en la lista (las que tienen mensajes nuevos salen primero con 🔴), lee y responde. Verás ✓ enviado o ✓✓ leído. El menú lateral avisa cuántos mensajes tienes sin leer. Si una paciente describe un **signo de alarma**, aparece también en «Consultas y alertas». |
| **Agenda y citas** | Ver la agenda diaria, semanal o mensual; **confirmar**, **reprogramar**, **cancelar** o marcar **atendida**; registrar una cita para una paciente (queda confirmada). |
| **Servicios** (de la obstetra: embarazo, parto, estimulación prenatal, prevención de cáncer, anticonceptivos/DIU, salud sexual e ITS, chequeos) | Crear, editar, activar o desactivar servicios; fijar su duración y el texto de preparación. Los cambios se reflejan al instante en la página de la paciente y en el asistente. |
| **Horarios y bloqueos** | Definir la disponibilidad semanal (por día y rangos), y bloquear fechas u horas (feriados, capacitaciones). Un bloqueo **no cancela** citas ya reservadas: gestiónalas en «Agenda y citas». |
| **Consultas y alertas** | Revisar los **signos de alarma** detectados y las consultas **derivadas** al no poder el asistente responder. Escribe una nota y márcalas como revisadas. Contacta a la paciente por los medios del consultorio. |
| **Configurar asistente** | Editar preguntas frecuentes, palabras clave por intención y la lista de signos de alarma, **sin tocar el código**. Los cambios se aplican al siguiente mensaje. |
| **Pagos e ingresos** | **Pagos por verificar:** compara el número de operación con tu Yape o tu banca y aprueba (la cita queda confirmada) o rechaza con un motivo. También ves ingresos, devoluciones por hacer y comprobantes. |
| **Contenido y anuncios** | Crear, editar, ordenar, ocultar o eliminar las tarjetas educativas y los anuncios que ven las visitantes en la portada y las pacientes en su inicio. Escribe información general; evita diagnósticos y tratamientos. |
| **Estadísticas y ML** | Uso del asistente (cómo se resolvieron los mensajes, derivaciones) e indicadores del modelo de machine learning. |
| **Reportes y respaldo** | Exportar citas, pacientes, alertas y uso anonimizado en CSV; descargar y restaurar copias de seguridad. |
| **Actividad** | Registro de operaciones sensibles (quién hizo qué y cuándo). |

## Cómo modificar datos sin editar código
* **Cambiar un horario:** *Horarios y bloqueos → ✏️ Editar…*. **Bloquear un día:** formulario «Bloqueos puntuales».
* **Agregar un servicio:** *Servicios → Nuevo servicio*. Pon palabras clave («ecografía; eco») para que el asistente lo reconozca.
* **Agregar una pregunta frecuente:** *Configurar asistente → Preguntas frecuentes → ➕*. Incluye palabras clave separadas por «;». No escribas diagnósticos ni tratamientos.
* **Enseñar una palabra nueva al asistente:** *Palabras clave por intención*, elige la intención y agrega la frase.
* **Agregar un signo de alarma:** pestaña *Signos de alarma*. Siempre debe quedar al menos uno activo.

## Buenas prácticas
* El chat directo **no avisa al celular**: entra al panel con frecuencia en tu horario de atención. Si una paciente necesita ayuda urgente, pídele que acuda a emergencia; el chat no es inmediato.
* Revisa las alertas **a diario**; el sistema avisa a la paciente que busque atención urgente, pero **no sustituye** tu contacto.
* Valida los textos de preparación y la lista de signos de alarma antes de usar el sistema con pacientes reales.
* Descarga una **copia de seguridad** con frecuencia, sobre todo si usas un servicio en la nube gratuito.
* Cierra sesión al terminar; la sesión también expira tras 30 minutos de inactividad.
