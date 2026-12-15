"""Chat directo: la paciente escribe a su obstetra y la obstetra responde desde una bandeja con todas sus pacientes.

La lista de mensajes es un «fragmento» que se actualiza solo cada pocos segundos (como un chat). Como la conexión a la base
de datos de la carga principal ya está cerrada cuando el fragmento se vuelve a ejecutar, el fragmento abre la suya.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime

import streamlit as st

from config import marca, settings
from database import db
from modules import mensajes
from modules.permisos import AccesoDenegado
from modules.seguridad import ErrorValidacion
from ui import sesion, tema

K_ERROR, K_ALARMA = "msg_error", "msg_alarma"


@contextmanager
def _conexion():
    """Conexión propia para el fragmento (las pruebas la reemplazan por la de la base en memoria)."""
    conn = db.conectar()
    try:
        yield conn
    finally:
        conn.close()


def _hora(iso: str) -> str:
    d = datetime.strptime(iso, "%Y-%m-%d %H:%M:%S")
    hoy = settings.ahora_lima().date()
    return d.strftime("%H:%M") if d.date() == hoy else d.strftime("%d/%m %H:%M")


@st.fragment(run_every=settings.MENSAJES_REFRESCO_SEG)
def _hilo(actor: dict, paciente_id: int, vacio: str) -> None:
    """Muestra la conversación y la mantiene al día. Marca como leídos los mensajes de la otra persona."""
    if sesion.expirada():  # un fragmento no renueva la sesión: si venció, se fuerza la carga completa (cierra la sesión)
        st.rerun()
        return
    soy_admin = actor["rol"] == "administrador"
    with _conexion() as conn:
        nuevos = mensajes.marcar_leidos(conn, actor, paciente_id)
        lista = mensajes.listar(conn, actor, paciente_id)
    if nuevos:
        st.rerun()  # actualiza el aviso de «mensajes sin leer» del menú lateral
    if not lista:
        st.caption(vacio)
    for m in lista:
        mio = (m["emisor"] == "obstetra") == soy_admin
        avatar = "🩺" if m["emisor"] == "obstetra" else "👩"
        with st.chat_message("user" if mio else "assistant", avatar=avatar):
            st.markdown(mensajes.texto_seguro_markdown(m["texto"]))
            estado = (" · ✓✓ leído" if m["leido_en"] else " · ✓ enviado") if mio else ""
            st.caption(f"{_hora(m['creado_en'])}{estado}")


def _avisos_pendientes() -> None:
    error = st.session_state.pop(K_ERROR, None)
    if error:
        st.warning(error)
    if st.session_state.pop(K_ALARMA, None):
        st.error(mensajes.AVISO_URGENCIA_CHAT)


def _caja_envio(conn, actor: dict, paciente_id: int, placeholder: str, clave: str) -> None:
    texto = st.chat_input(placeholder, max_chars=settings.MAX_LONGITUD_MENSAJE, key=clave)
    if not texto:
        return
    try:
        if mensajes.enviar(conn, actor, paciente_id, texto)["alarma"]:
            st.session_state[K_ALARMA] = True
    except (ErrorValidacion, AccesoDenegado) as exc:
        st.session_state[K_ERROR] = str(exc)
    st.rerun()


def chat_paciente(conn, actor: dict) -> None:
    tema.encabezado("💬 Chat con tu obstetra", "Escríbele directamente; te responde en su horario de atención")
    tema.aviso("Este chat <b>no es inmediato</b> y <b>no sirve para urgencias</b>. Si tienes sangrado, pérdida de líquido, dolor intenso, fiebre alta "
               "o sientes que tu bebé se mueve menos, acude <b>de inmediato</b> a un servicio de emergencia. Tus mensajes los ve solo tu obstetra.")
    wa = marca.whatsapp_link("Hola, soy paciente y tengo una consulta")
    if wa:
        st.caption(f"¿Necesitas respuesta más rápida? También puedes escribirle por [WhatsApp]({wa}).")
    _avisos_pendientes()
    _hilo(actor, actor["paciente_id"], "Aún no hay mensajes. Escríbele a tu obstetra abajo 👇")
    _caja_envio(conn, actor, actor["paciente_id"], "Escribe tu mensaje a la obstetra…", "msg_entrada_paciente")


def bandeja_admin(conn, actor: dict) -> None:
    tema.encabezado("💬 Mensajes de pacientes", "Conversaciones directas con tus pacientes")
    st.caption("Son datos de salud: no compartas capturas ni los comentes fuera del consultorio. Para urgencias, indica a la paciente que acuda a emergencia.")
    lista = mensajes.conversaciones(conn, actor)
    if not lista:
        st.info("Aún no hay pacientes con cuenta. Cuando se registren podrás conversar con ellas aquí.")
        return
    por_id = {c["paciente_id"]: c for c in lista}

    def etiqueta(pid) -> str:
        c = por_id[pid]
        return f"{'🔴 ' + str(c['sin_leer']) + ' nuevo(s) · ' if c['sin_leer'] else ''}{c['nombre']}" + (f" · último {_hora(c['ultimo'])}" if c["ultimo"] else " · sin mensajes")

    elegido = st.selectbox("Paciente", list(por_id), format_func=etiqueta, key="msg_paciente_sel")
    paciente = por_id[elegido]
    if paciente["telefono"]:
        st.caption(f"📱 {paciente['telefono']}")
    _avisos_pendientes()
    _hilo(actor, elegido, "Todavía no hay mensajes con esta paciente. Escribe abajo para iniciar la conversación.")
    _caja_envio(conn, actor, elegido, f"Responder a {paciente['nombre'].split(' ')[0]}…", "msg_entrada_admin")
