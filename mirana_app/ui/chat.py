"""Interfaz de chat del asistente virtual: para pacientes con sesión y versión informativa para visitantes."""
from __future__ import annotations

import hashlib

import streamlit as st

from config import marca, settings
from modules import voz
from modules.asistente.motor import Asistente, estado_inicial
from modules.pasarela import ocultar_tarjetas
from ui import checkout, tema

NOMBRE = marca.NOMBRE_IA
BIENVENIDA = (f"¡Hola! 👋 Soy **{NOMBRE}**, la asistente virtual con inteligencia artificial de {marca.NOMBRE_MARCA}. Puedo **reservar, reprogramar "
              "o cancelar** tus citas, **guiarte para pagarlas con Yape o transferencia** (adelanto o pago completo), mostrarte tus citas y pagos, contarte sobre "
              "servicios, precios y horarios, y resolver preguntas frecuentes. ¿En qué te ayudo?")
BIENVENIDA_PUBLICA = (f"¡Hola! 👋 Soy **{NOMBRE}**, la asistente virtual con inteligencia artificial. Sin iniciar sesión puedo contarte sobre **servicios, precios, horarios y "
                      "preguntas frecuentes**. Para reservar o cambiar una cita, inicia sesión o crea tu cuenta. Prueba escribiendo: «¿qué servicios ofrecen?»")
MAX_MENSAJES_VISITANTE = 40


AVISO_PRIVACIDAD_VOZ = ("🔒 Tu voz se convierte en texto con un servicio externo (Google) y la voz de la respuesta la genera otro (Microsoft). "
                        "No guardamos tus audios. Por tu privacidad, no digas datos de tarjetas ni claves.")


def _mostrar_mensaje(m: dict) -> None:
    if m.get("tipo") == "alarma":
        st.error(m["texto"])
    elif m.get("tipo") == "seguridad":
        st.warning(m["texto"])
    else:
        st.markdown(("🎤 " if m.get("voz") else "") + m["texto"])


def _procesar_mensaje(conn, actor, pref: str, entrada: str, hablar: bool, por_voz: bool = False) -> None:
    """Envía un mensaje (escrito o dictado) a miraIA, guarda la conversación y, si corresponde, prepara la voz de la respuesta."""
    k_msgs, k_est, k_audio, k_aviso = f"{pref}_mensajes", f"{pref}_estado", f"{pref}_audio", f"{pref}_voz_aviso"
    st.session_state[k_msgs].append({"rol": "user", "texto": ocultar_tarjetas(entrada), "tipo": "normal", "voz": por_voz})  # nunca se muestra un n.º de tarjeta
    respuesta, nuevo = Asistente(conn, actor).responder(entrada, st.session_state[k_est])
    st.session_state[k_est] = nuevo
    st.session_state[k_msgs].append({"rol": "assistant", "texto": respuesta["texto"], "tipo": respuesta["tipo"]})
    st.session_state.pop(k_audio, None)
    if hablar:
        audio = voz.sintetizar(respuesta["texto"])
        if audio:
            st.session_state[k_audio] = {"idx": len(st.session_state[k_msgs]) - 1, "bytes": audio, "auto": True}
        else:
            st.session_state[k_aviso] = "No pude generar la voz esta vez; te dejé la respuesta escrita."


def _entrada_de_voz(conn, actor, pref: str) -> None:
    """Micrófono: graba, pasa a texto y lo envía como un mensaje más. Un audio ya procesado no se vuelve a procesar al refrescar."""
    if not hasattr(st, "audio_input") or not voz.reconocimiento_disponible():
        return
    k_n, k_dig, k_err = f"{pref}_voz_n", f"{pref}_voz_dig", f"{pref}_voz_error"
    with st.expander("🎙️ Hablar con " + NOMBRE + " (mensaje de voz)", expanded=False):
        st.caption(AVISO_PRIVACIDAD_VOZ)
        grabacion = st.audio_input("Graba tu mensaje y pulsa el botón de detener", key=f"voz_{pref}_{st.session_state.get(k_n, 0)}")
        if grabacion is None:
            st.session_state.pop(k_err, None)
            return
        datos = grabacion.getvalue()
        digest = hashlib.sha256(datos).hexdigest()
        if st.session_state.get(k_dig) == digest:  # ya se procesó (o falló): solo se muestra el error, sin reintentar
            if st.session_state.get(k_err):
                st.warning(st.session_state[k_err])
            return
        st.session_state[k_dig] = digest
        with st.spinner("Escuchándote…"):
            res = voz.transcribir(datos)
        if not res.ok:
            st.session_state[k_err] = res.error
            st.warning(res.error)
            return
        st.session_state.pop(k_err, None)
        _procesar_mensaje(conn, actor, pref, res.texto, hablar=True, por_voz=True)
        st.session_state[k_n] = st.session_state.get(k_n, 0) + 1  # cambia la clave del micrófono: queda listo para otro mensaje
        st.rerun()


def _conversar(conn, actor, pref: str, bienvenida: str, limite: int | None = None) -> None:
    k_msgs, k_est, k_audio, k_aviso = f"{pref}_mensajes", f"{pref}_estado", f"{pref}_audio", f"{pref}_voz_aviso"
    if k_msgs not in st.session_state:
        st.session_state[k_msgs] = [{"rol": "assistant", "texto": bienvenida, "tipo": "normal"}]
        st.session_state[k_est] = estado_inicial()
    audio = st.session_state.get(k_audio)
    for i, m in enumerate(st.session_state[k_msgs]):
        with st.chat_message(m["rol"]):
            _mostrar_mensaje(m)
            if audio and audio["idx"] == i:  # voz de la última respuesta: se reproduce sola una vez y luego queda el reproductor
                st.audio(audio["bytes"], format="audio/mpeg", autoplay=audio["auto"])
                audio["auto"] = False
    aviso = st.session_state.pop(k_aviso, None)
    if aviso:
        st.caption(aviso)
    pendiente = st.session_state[k_est].get("pago_pendiente")
    if pendiente and actor is not None:  # formulario seguro de pago dentro de la conversación
        res = checkout.formulario_seguro(conn, actor, pendiente["cita_id"], pendiente["modalidad"], pendiente["metodo"],
                                         pendiente["monto"], f"chat_{pendiente['cita_id']}")
        if res is not None:
            resp, nuevo = Asistente(conn, actor).pago_completado(st.session_state[k_est], res)
            st.session_state[k_est] = nuevo
            st.session_state[k_msgs].append({"rol": "assistant", "texto": resp["texto"], "tipo": "normal"})
            st.rerun()
        if st.button("Cancelar este pago", key=f"cancelar_pago_{pref}"):
            _, nuevo = Asistente(conn, actor).responder("salir", st.session_state[k_est])
            st.session_state[k_est] = nuevo
            st.session_state[k_msgs].append({"rol": "assistant", "texto": "Listo, cancelé el pago. Tu horario sigue retenido unos minutos; "
                                                                           "escribe «quiero pagar» cuando quieras retomarlo.", "tipo": "normal"})
            st.rerun()
    enviados = sum(1 for m in st.session_state[k_msgs] if m["rol"] == "user")
    if limite is not None and enviados >= limite:
        wa = f" Escríbenos al WhatsApp {marca.whatsapp_visible()}." if marca.whatsapp_link() else ""
        st.info("Llegaste al límite de mensajes de esta conversación. Crea tu cuenta para seguir conversando." + wa)
        return
    _entrada_de_voz(conn, actor, pref)
    leer = False
    if voz.sintesis_disponible():
        leer = st.checkbox("🔊 Leer también en voz alta mis respuestas escritas", value=False, key=f"leer_{pref}")
    entrada = st.chat_input("Escribe tu mensaje…", max_chars=settings.MAX_LONGITUD_MENSAJE * 3, key=f"entrada_{pref}")
    if entrada:
        _procesar_mensaje(conn, actor, pref, entrada, hablar=leer)
        st.rerun()
    if st.button("🔄 Empezar una conversación nueva", key=f"nuevo_{pref}"):
        for k in (k_msgs, k_est, k_audio, k_aviso, f"{pref}_voz_dig", f"{pref}_voz_error"):
            st.session_state.pop(k, None)
        st.rerun()


def mostrar_chat(conn, actor: dict) -> None:
    tema.encabezado(f"{NOMBRE} · asistente con IA", "Reserva, paga y consulta conversando")
    tema.aviso_asistente_automatico()
    _conversar(conn, actor, "chat", BIENVENIDA)


def mostrar_chat_publico(conn) -> None:
    """Chat para visitantes sin sesión: solo información general (no puede crear ni modificar citas)."""
    tema.aviso_asistente_automatico()
    _conversar(conn, None, "chat_pub", BIENVENIDA_PUBLICA, MAX_MENSAJES_VISITANTE)
