"""Manejo de sesión: usuario autenticado, expiración por inactividad y cierre de sesión."""
from __future__ import annotations

from datetime import timedelta

import streamlit as st

from config import settings

CLAVES = ("actor", "ultimo_movimiento", "chat_estado", "chat_mensajes", "chat_pub_estado", "chat_pub_mensajes", "pagina_admin", "pagina_paciente",
          "msg_error", "msg_alarma", "msg_paciente_sel")


def iniciar(actor: dict) -> None:
    cerrar()
    st.session_state["actor"] = actor
    st.session_state["ultimo_movimiento"] = settings.ahora_lima()


def actor_actual() -> dict | None:
    """Devuelve el usuario con sesión vigente; cierra la sesión si estuvo inactiva demasiado tiempo."""
    actor = st.session_state.get("actor")
    if not actor:
        return None
    ultimo = st.session_state.get("ultimo_movimiento")
    ahora = settings.ahora_lima()
    if ultimo is None or ahora - ultimo > timedelta(minutes=settings.MINUTOS_INACTIVIDAD_SESION):
        cerrar()
        st.session_state["aviso_login"] = "Tu sesión expiró por inactividad. Inicia sesión nuevamente."
        return None
    st.session_state["ultimo_movimiento"] = ahora
    return actor


def expirada() -> bool:
    """¿Venció la sesión por inactividad? A diferencia de actor_actual(), NO renueva el reloj (lo usan las actualizaciones automáticas)."""
    ultimo = st.session_state.get("ultimo_movimiento")
    return ultimo is None or settings.ahora_lima() - ultimo > timedelta(minutes=settings.MINUTOS_INACTIVIDAD_SESION)


def cerrar() -> None:
    for k in CLAVES:
        st.session_state.pop(k, None)
