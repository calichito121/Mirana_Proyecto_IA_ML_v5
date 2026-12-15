"""Configuración central del proyecto Mirana.

Los secretos (contraseña del administrador, códigos, etc.) NUNCA se escriben en el
código: se leen de variables de entorno o de los secretos de Streamlit
(.streamlit/secrets.toml, que está excluido de Git mediante .gitignore).
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Ruta de la base de datos SQLite (se puede cambiar con la variable MIRANA_DB_PATH).
DB_PATH = Path(os.environ.get("MIRANA_DB_PATH", BASE_DIR / "data" / "mirana.db"))

# Modelo de machine learning y sus reportes.
MODELO_PATH = BASE_DIR / "models" / "modelo_intenciones.joblib"
METRICAS_PATH = BASE_DIR / "models" / "metricas_modelo.json"
DATASET_PATH = BASE_DIR / "data" / "dataset_intenciones_sintetico.csv"
PRUEBA_INDEPENDIENTE_PATH = BASE_DIR / "data" / "prueba_desarrollo_intenciones.csv"
PRUEBA_FINAL_PATH = BASE_DIR / "data" / "prueba_final_intenciones.csv"

# Perú (Lima) usa UTC-5 todo el año, sin horario de verano.
ZONA_LIMA = timezone(timedelta(hours=-5))

NOMBRE_APP = "Mirana Consultores · Obstetricia"
VERSION_CONSENTIMIENTO = "v1.0-2026"
TEXTO_CONSENTIMIENTO = (
    "Autorizo a Mirana Consultores S.A.C. a tratar mis datos personales (nombre, teléfono, "
    "correo y datos de mis citas) con la única finalidad de gestionar mis citas y consultas. "
    "Entiendo que los datos de salud son datos sensibles protegidos por la Ley N.° 29733, que el "
    "asistente virtual es un sistema automático que no diagnostica ni receta, y que puedo "
    "ejercer mis derechos de acceso, rectificación, cancelación y oposición solicitándolo al consultorio."
)

# Parámetros de seguridad.
MAX_INTENTOS_FALLIDOS = 5
MINUTOS_BLOQUEO = 10
MINUTOS_INACTIVIDAD_SESION = 30
MAX_LONGITUD_MENSAJE = 1000
DIAS_MAXIMOS_RESERVA = 60
UMBRAL_CONFIANZA_ML = 0.55

# Chat directo paciente <-> obstetra (modules/mensajes.py).
MENSAJES_MAX_POR_VENTANA = 15        # una paciente no puede enviar más de N mensajes...
MENSAJES_VENTANA_MIN = 10            # ...en esta cantidad de minutos (evita saturar a la obstetra)
MENSAJES_VISIBLES = 100              # últimos mensajes que se muestran en pantalla
MENSAJES_REFRESCO_SEG = 6            # cada cuántos segundos se busca si llegaron mensajes nuevos

# Voz de miraIA (mensajes de audio y respuestas habladas). Ver modules/voz.py.
VOZ_MAX_SEGUNDOS_AUDIO = 60          # un mensaje de voz más largo se rechaza (evita abusos y esperas)
VOZ_MAX_BYTES_AUDIO = 4 * 1024 * 1024
VOZ_MAX_CARACTERES_RESPUESTA = 700   # lo que miraIA lee en voz alta; el resto se deja escrito en pantalla
VOZ_IDIOMA_RECONOCIMIENTO = "es-PE"
VOZ_TTS_POR_DEFECTO = "es-PE-CamilaNeural"   # voz neuronal femenina peruana (cambiable con el secreto MIRANA_VOZ)

# Pagos: Yape y transferencia con verificación manual de la obstetra.
MONEDA = "S/"
PORCENTAJE_ADELANTO_BASE = 30      # adelanto voluntario cuando el riesgo de inasistencia es bajo
HORAS_VERIFICACION_PAGO = 24         # tiempo que se mantiene el horario mientras la obstetra verifica un pago informado
HORAS_REINTENTO_PAGO = 2             # tiempo extra para volver a informar el pago si fue rechazado
MINUTOS_RETENCION_HORARIO = 15     # tiempo que se reserva un horario mientras la paciente paga
HORAS_REEMBOLSO = 24               # cancelación con al menos estas horas de anticipación = reembolso del adelanto
MODELO_INASISTENCIA_PATH = BASE_DIR / "models" / "modelo_inasistencia.joblib"
METRICAS_INASISTENCIA_PATH = BASE_DIR / "models" / "metricas_inasistencia.json"
DATASET_INASISTENCIA_PATH = BASE_DIR / "data" / "historial_citas_sintetico.csv"
# Depósito dinámico según el riesgo de inasistencia estimado por el modelo de ML.
UMBRAL_RIESGO_MEDIO = 0.20
UMBRAL_RIESGO_ALTO = 0.40
DEPOSITO_RIESGO_MEDIO = 30         # % del precio exigido como adelanto
DEPOSITO_RIESGO_ALTO = 50


def ahora_lima() -> datetime:
    """Fecha y hora actual de Lima, sin zona horaria (naive) para guardarla como texto."""
    return datetime.now(ZONA_LIMA).replace(tzinfo=None, microsecond=0)


def obtener_secreto(nombre: str, por_defecto: str | None = None) -> str | None:
    """Lee un secreto desde variables de entorno o desde st.secrets (si existe)."""
    valor = os.environ.get(nombre)
    if valor:
        return valor
    try:  # st.secrets solo existe/funciona dentro de Streamlit y con secrets.toml
        import streamlit as st

        if nombre in st.secrets:
            return str(st.secrets[nombre])
    except Exception:  # noqa: BLE001 - cualquier fallo significa "no hay secreto"
        pass
    return por_defecto
