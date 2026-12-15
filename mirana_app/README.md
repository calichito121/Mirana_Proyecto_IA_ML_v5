# Obstetra Erika Sandy Huanilo · Plataforma web con miraIA

Plataforma para gestionar citas, pagos y consultas de un consultorio obstétrico, con la asistente virtual **miraIA** (inteligencia artificial: reglas más
machine learning) y dos roles: **obstetra/administradora** y **paciente**. Hecha con herramientas gratuitas y de código abierto
(Python, Streamlit, SQLite, pandas, scikit-learn, joblib).

> El asistente **no diagnostica, no receta y no recomienda tratamientos**; las consultas sensibles se derivan a la obstetra. Los signos de alarma, los textos
> de preparación, los horarios y los **precios** que trae el sistema son **ejemplos**: la obstetra debe revisarlos desde el panel antes de publicar.

## Qué incluye
| Parte | Descripción |
|---|---|
| Portada profesional | Menú, foto, Conócenos (misión y visión), servicios, miraIA, cómo agendar, dónde queda con horario, preguntas frecuentes y WhatsApp |
| Aplicación web | Streamlit: login, registro con consentimiento, panel de la obstetra y área de la paciente |
| Base de datos | SQLite con 16 tablas, claves foráneas y un **índice único que impide citas duplicadas** |
| Pagos | **Yape (QR) y transferencia bancaria** con verificación de la obstetra; adelanto, pago completo y saldo; devoluciones; comprobantes |
| miraIA | Reserva, informa precios, guía el pago, reprograma, cancela, detecta signos de alarma y oculta tarjetas escritas en el chat |
| Chat directo | Cada paciente escribe a la obstetra (**💬 Chat con mi obstetra**) y ella responde desde **💬 Mensajes de pacientes**. Se actualiza solo, marca ✓/✓✓ leído, avisa los mensajes sin leer y crea una alerta si la paciente describe un signo de alarma |
| Voz de miraIA | La paciente graba un **mensaje de voz** y miraIA responde **hablando** (voz neuronal peruana). También puede leer en voz alta las respuestas a mensajes escritos |
| Machine learning | Intención del mensaje y riesgo de inasistencia (depósito dinámico), con scikit-learn y joblib |
| Seguridad | Hash `scrypt`, bloqueo tras 5 intentos, permisos por rol en la capa de datos, consultas parametrizadas, secretos fuera del código |
| Extras | Recordatorios por WhatsApp con un clic, calendario `.ics`, respaldo y restauración, exportación CSV protegida |
| Pruebas | 229 pruebas automatizadas (`python -m unittest discover -s tests -t .`) |

## Instalación rápida
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m database.crear_admin        # crea la cuenta de la obstetra (la clave no se guarda en el código)
streamlit run app.py
```
Se abre en `http://localhost:8501`. Detalle en `docs/MANUAL_INSTALACION_Y_EJECUCION.md`.

## Configuración (Secrets de Streamlit o variables de entorno)
```toml
MIRANA_ADMIN_CORREO = "correo@ejemplo.com"
MIRANA_ADMIN_NOMBRE = "Nombre de la obstetra"
MIRANA_ADMIN_CLAVE  = "una-clave-de-12-o-mas-caracteres-con-numeros1"
# Opcionales:
# MIRANA_WHATSAPP = "51950002588"      MIRANA_DIRECCION = "Calle ..., Carabayllo"
# MIRANA_VOZ = "es-PE-AlexNeural"      # voz de miraIA (por defecto es-PE-CamilaNeural; otras: es-MX-DaliaNeural, es-CO-SalomeNeural)
# MIRANA_CUENTA_BANCO / MIRANA_CUENTA_NUMERO / MIRANA_CUENTA_TITULAR / MIRANA_CUENTA_CCI
```

## Pacientes de ejemplo
En el panel: **Pacientes → Cargar pacientes de ejemplo (48)**, o `python -m database.ejemplos`. Crea 48 pacientes con cuenta, citas, pagos, consultas a
miraIA y alertas, **marcadas como sintéticas** (columna «Sintética») y con correos `@example.com`. No son pacientes reales: no las presentes como tales.
Las contraseñas se generan al azar y se entregan en un CSV (`credenciales_ejemplo.csv`, excluido de Git).

## Subir a GitHub sin perder archivos
El proyecto tiene más de 100 archivos y **arrastrarlos en la web de GitHub se corta a los 100 por vez**. Usa **GitHub Desktop** (Add local repository → Commit →
Push) o `git add . && git commit && git push`. Si falta algún archivo, la app lo dice en pantalla (`MANIFIESTO.txt`); en tu computadora: `python verificar_instalacion.py`.
En Streamlit: «Manage app → Reboot app».

## Estructura
```
app.py                    Punto de entrada y enrutador por rol
config/                   settings.py (parámetros, secretos) y marca.py (textos de la portada, WhatsApp, medios de pago)
database/                 schema.sql, db.py (conexión, migraciones, respaldo), catálogo inicial, crear_admin, ejemplos
modules/                  Negocio: pagos, riesgo, recordatorios, auth, permisos, seguridad, pacientes, servicios, agenda, citas, alertas...
modules/mensajes.py       Chat directo paciente ↔ obstetra (permisos, límites, alarmas)
modules/asistente/        miraIA: motor de estados, reglas, signos de alarma, modelo de intención
ml/ y models/             Entrenamiento y modelos guardados
ui/                       Portada, paciente, administradora, chat, caja de pago y tema visual
assets/                   Logo, foto de la obstetra, QR de Yape
tests/ y docs/            Pruebas y manuales
```

## Límites conocidos
* **Chat directo:** no es mensajería instantánea real: la pantalla consulta la base cada ~6 segundos y solo mientras está abierta. **No envía avisos** al celular ni al correo cuando llega un mensaje; la obstetra debe abrir el panel (el menú muestra los mensajes sin leer). Para urgencias el sistema indica acudir a emergencia.
* **Voz:** el audio de la paciente se convierte en texto con el reconocimiento de voz gratuito de Google y la respuesta se vocaliza con Microsoft (edge-tts, con gTTS de respaldo). Son servicios externos y gratuitos sin garantía de disponibilidad; no se guardan audios. Si se exige que nada salga del servidor, hay que usar un modelo local (faster-whisper + Piper). Si el servicio falla, miraIA responde por escrito.
* Los pagos **se verifican manualmente**: el sistema no ve el dinero. No se cobra con tarjeta (requeriría una pasarela comercial con comisión).
* La devolución de dinero es manual. En la nube gratuita el disco puede borrarse: usa «Reportes y respaldo».
* Los modelos de ML se entrenaron con datos sintéticos; su rendimiento con usuarias reales no está medido.
* Un solo profesional por agenda.
