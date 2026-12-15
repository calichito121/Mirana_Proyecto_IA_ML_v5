"""Voz de miraIA: entiende mensajes de audio y responde hablando.

Entrada (voz -> texto): reconocimiento de voz de Google vía la librería «SpeechRecognition» (sin clave ni costo).
Salida  (texto -> voz): voz neuronal «es-PE-CamilaNeural» (edge-tts, sin clave ni costo); si falla, gTTS como respaldo.

Este módulo NO depende de Streamlit (se puede probar solo). Nunca guarda audios en disco ni escribe en los logs lo
que la persona dijo: el audio y el texto viven solo en memoria durante la petición.

PRIVACIDAD: ambos servicios son externos. El audio de la paciente viaja a Google (para pasarlo a texto) y el texto
de la respuesta viaja a Microsoft (para convertirlo en voz). La interfaz lo avisa; si se necesita que nada salga del
servidor, hay que cambiar estas dos funciones por un modelo local (p. ej. faster-whisper y Piper).
"""
from __future__ import annotations

import asyncio
import importlib.util
import io
import logging
import re
import wave
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from config import settings

_log = logging.getLogger(__name__)
_TIMEOUT_TTS = 20  # segundos


@dataclass
class Transcripcion:
    ok: bool
    texto: str = ""
    error: str = ""


# ------------------------------------------------------------------ disponibilidad
def reconocimiento_disponible() -> bool:
    return importlib.util.find_spec("speech_recognition") is not None


def sintesis_disponible() -> bool:
    return importlib.util.find_spec("edge_tts") is not None or importlib.util.find_spec("gtts") is not None


# ------------------------------------------------------------------ voz -> texto
def validar_audio(datos: bytes) -> str | None:
    """Devuelve None si el audio es aceptable, o el motivo del rechazo (en lenguaje claro)."""
    if not datos:
        return "No recibí audio. Intenta grabar de nuevo."
    if len(datos) > settings.VOZ_MAX_BYTES_AUDIO:
        return "El audio es demasiado grande. Graba un mensaje más corto."
    try:
        with wave.open(io.BytesIO(datos), "rb") as w:
            segundos = w.getnframes() / float(w.getframerate() or 1)
    except (wave.Error, EOFError):
        return "No pude leer el audio. Intenta grabar de nuevo."
    if segundos < 0.4:
        return "El audio fue muy corto. Mantén la grabación un poco más y habla claro."
    if segundos > settings.VOZ_MAX_SEGUNDOS_AUDIO:
        return f"El mensaje de voz dura más de {settings.VOZ_MAX_SEGUNDOS_AUDIO} segundos. Divídelo en partes más cortas."
    return None


def transcribir(datos: bytes) -> Transcripcion:
    """Convierte un audio WAV en texto. Nunca lanza excepciones: devuelve un mensaje para mostrar a la persona."""
    motivo = validar_audio(datos)
    if motivo:
        return Transcripcion(False, error=motivo)
    if not reconocimiento_disponible():
        return Transcripcion(False, error="El reconocimiento de voz no está instalado en este servidor (falta «SpeechRecognition»).")
    import speech_recognition as sr

    reconocedor = sr.Recognizer()
    reconocedor.operation_timeout = 15
    try:
        with sr.AudioFile(io.BytesIO(datos)) as fuente:
            audio = reconocedor.record(fuente)
        texto = reconocedor.recognize_google(audio, language=settings.VOZ_IDIOMA_RECONOCIMIENTO)
    except sr.UnknownValueError:
        return Transcripcion(False, error="No logré entender el audio. Habla un poco más cerca y claro, o escríbeme tu mensaje.")
    except sr.RequestError:
        return Transcripcion(False, error="El servicio de reconocimiento de voz no respondió. Inténtalo de nuevo o escríbeme tu mensaje.")
    except Exception as exc:  # noqa: BLE001 - el audio de una persona nunca debe tumbar la aplicación
        _log.warning("Fallo al transcribir (%s)", type(exc).__name__)  # solo el tipo de error: jamás el contenido
        return Transcripcion(False, error="No pude procesar el audio. Escríbeme tu mensaje, por favor.")
    texto = (texto or "").strip()
    if not texto:
        return Transcripcion(False, error="No logré entender el audio. Escríbeme tu mensaje, por favor.")
    return Transcripcion(True, texto=texto[: settings.MAX_LONGITUD_MENSAJE * 3])


# ------------------------------------------------------------------ texto -> voz
_MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
_EMOJIS = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0000FE0F\U0000200D\U00002B00-\U00002BFF\U00002190-\U000021FF]+")


def _fecha_hablada(m: re.Match) -> str:
    d, mes, anio = int(m.group(1)), int(m.group(2)), m.group(3)
    return f"{d} de {_MESES[mes - 1]} de {anio}" if 1 <= mes <= 12 and 1 <= d <= 31 else m.group(0)


def _soles_hablados(m: re.Match) -> str:
    entero, _, dec = m.group(1).replace(",", ".").partition(".")
    dec = (dec + "00")[:2]
    base = f"{int(entero)} soles"
    return base if dec == "00" else f"{base} con {int(dec)} céntimos"


def texto_para_voz(texto: str, max_caracteres: int | None = None) -> str:
    """Prepara el texto de miraIA para leerlo en voz alta: quita formato y emojis, dice bien los montos y fechas,
    y lo recorta en un final de oración si es muy largo (lo demás queda escrito en pantalla)."""
    limite = max_caracteres or settings.VOZ_MAX_CARACTERES_RESPUESTA
    t = texto or ""
    t = re.sub(r"\[([^\]]+)\]\((?:https?://)?[^)]*\)", r"\1", t)      # [texto](enlace) -> texto
    t = re.sub(r"https?://\S+|www\.\S+", "el enlace que ves en pantalla", t)
    t = re.sub(r"[*_`#>|~]+", "", t)                                      # marcas de Markdown
    t = re.sub(r"(?m)^\s*[-•·]\s+", "", t)                                # viñetas
    t = _EMOJIS.sub("", t)
    t = re.sub(r"S/\.?\s*(\d+(?:[.,]\d+)?)", _soles_hablados, t)
    t = re.sub(r"(\d+)\s*%", r"\1 por ciento", t)
    t = re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", _fecha_hablada, t)
    t = re.sub(r"(\d{1,2}:\d{2})\s*[–-]\s*(\d{1,2}:\d{2})", r"\1 a \2", t)   # 09:00–13:00 -> 09:00 a 13:00
    t = re.sub(r"\b\d{8,}\b", lambda m: " ".join(m.group()), t)          # teléfonos y cuentas: dígito por dígito
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", ". ", t)
    t = re.sub(r"\s*\n\s*", ". ", t)
    t = re.sub(r"([.!?:;])\s*\.", r"\1", t)
    t = re.sub(r"\.{2,}", ".", t).strip(" .")
    if len(t) <= limite:
        return t
    corte = max(t.rfind(". ", 0, limite), t.rfind("? ", 0, limite), t.rfind("! ", 0, limite))
    corte = corte if corte > limite // 2 else limite
    return t[: corte + 1].strip() + " El resto lo puedes leer en pantalla."


async def _edge_tts(texto: str, voz: str) -> bytes:
    import edge_tts

    async def _todo() -> bytes:
        trozos = []
        async for pieza in edge_tts.Communicate(texto, voz).stream():
            if pieza["type"] == "audio":
                trozos.append(pieza["data"])
        return b"".join(trozos)

    return await asyncio.wait_for(_todo(), timeout=_TIMEOUT_TTS)


def _ejecutar(corrutina) -> bytes:
    """Corre la corrutina en un hilo propio con su bucle de eventos (así no choca con el de Streamlit)."""
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        return pool.submit(asyncio.run, corrutina).result(timeout=_TIMEOUT_TTS + 5)
    finally:
        pool.shutdown(wait=False)


def _gtts(texto: str) -> bytes:
    from gtts import gTTS

    salida = io.BytesIO()
    gTTS(texto, lang="es", tld="com.mx").write_to_fp(salida)
    return salida.getvalue()


def sintetizar(texto: str) -> bytes | None:
    """Devuelve audio MP3 con la voz de miraIA, o None si no se pudo (la respuesta escrita igual se muestra)."""
    hablado = texto_para_voz(texto)
    if not hablado:
        return None
    voz = settings.obtener_secreto("MIRANA_VOZ", settings.VOZ_TTS_POR_DEFECTO) or settings.VOZ_TTS_POR_DEFECTO
    if importlib.util.find_spec("edge_tts") is not None:
        try:
            audio = _ejecutar(_edge_tts(hablado, voz))
            if audio:
                return audio
        except Exception as exc:  # noqa: BLE001 - se prueba el respaldo
            _log.warning("edge-tts falló (%s); se usa el respaldo", type(exc).__name__)
    if importlib.util.find_spec("gtts") is not None:
        try:
            return _gtts(hablado) or None
        except Exception as exc:  # noqa: BLE001
            _log.warning("gTTS falló (%s)", type(exc).__name__)
    return None
