"""Estilos visuales (tema suave de consultorio obstétrico) y componentes de interfaz reutilizables."""
from __future__ import annotations

import base64
from functools import lru_cache

import streamlit as st

from config import settings
from ui import portada

RUTA_LOGO = settings.BASE_DIR / "assets" / "logo_sandy_256.png"
RUTA_FOTO = settings.BASE_DIR / "assets" / "obstetra_640.webp"

CSS = """
<style>
.block-container { padding-top: 1.4rem; max-width: 1180px; }
h1, h2, h3 { color: var(--azul); letter-spacing: -0.01em; }
.mir-hero { display:flex; align-items:center; gap:1rem; background:linear-gradient(135deg,#EEF7F6 0%,#F7FAFB 100%); border:1px solid var(--borde); border-radius:18px; padding:1.2rem 1.5rem; margin-bottom:1rem; }
.mir-hero .mir-logo { width:60px; height:60px; flex:0 0 auto; }
.mir-hero h1 { margin:0 0 .2rem 0; font-size:1.7rem; }
.mir-hero p { margin:0; color:var(--suave); }
.mir-card { background:#fff; border:1px solid var(--borde); border-radius:14px; padding:1rem 1.1rem; box-shadow:0 1px 3px rgba(11,60,73,.06); margin-bottom:.7rem; }
.mir-badge { display:inline-block; padding:.12rem .6rem; border-radius:999px; font-size:.78rem; font-weight:600; }
.mir-pendiente { background:#FFF3CD; color:#7A5B00; } .mir-confirmada { background:#D9F2E3; color:#14633B; }
.mir-cancelada { background:#F6D9DD; color:#8A1F2F; } .mir-atendida { background:#DDE8F7; color:#1F4A8A; }
.mir-aviso { background:var(--teal-claro); border-left:4px solid var(--teal); padding:.6rem .9rem; border-radius:8px; font-size:.88rem; color:#17504F; margin:.4rem 0 1rem 0; }
div[data-testid="stMetric"] { background:#fff; border:1px solid var(--borde); border-radius:14px; padding:.8rem 1rem; }
.stButton > button, .stFormSubmitButton > button { border-radius:10px; font-weight:600; }
@media (max-width: 640px) { .block-container { padding-left:.8rem; padding-right:.8rem; } .mir-hero { padding:1rem; } .mir-hero h1 { font-size:1.35rem; } }
</style>
"""


def aplicar_tema() -> None:
    st.markdown(f"<style>{portada.CSS}</style>", unsafe_allow_html=True)
    st.markdown(CSS, unsafe_allow_html=True)


@lru_cache(maxsize=1)
def _logo_base64() -> str:
    try:
        return base64.b64encode(RUTA_LOGO.read_bytes()).decode("ascii")
    except OSError:
        return ""


@lru_cache(maxsize=1)
def foto_base64() -> str:
    """Foto de la obstetra (círculo, WebP liviano) lista para incrustar en el HTML; vacía si el archivo no está."""
    try:
        return base64.b64encode(RUTA_FOTO.read_bytes()).decode("ascii")
    except OSError:
        return ""


def logo_base64() -> str:
    return _logo_base64()


def logo_sidebar() -> None:
    """Muestra el logo arriba del menú lateral (si el archivo existe)."""
    if RUTA_LOGO.exists():
        st.sidebar.image(str(RUTA_LOGO), width=84)


def encabezado(titulo: str, subtitulo: str = "") -> None:
    sub = f"<p>{subtitulo}</p>" if subtitulo else ""
    logo = _logo_base64()
    img = f'<img class="mir-logo" alt="Logo" src="data:image/png;base64,{logo}"/>' if logo else ""
    st.markdown(f'<div class="mir-hero">{img}<div><h1>{titulo}</h1>{sub}</div></div>', unsafe_allow_html=True)


def aviso(texto: str) -> None:
    st.markdown(f'<div class="mir-aviso">{texto}</div>', unsafe_allow_html=True)


def aviso_asistente_automatico() -> None:
    aviso("🤖 Estás conversando con <b>miraIA</b>, un <b>asistente automático</b>. No diagnostica, no receta ni recomienda tratamientos; "
          "las consultas sensibles las revisa la obstetra. Ante una urgencia, acude a un servicio de emergencia.")


def insignia_estado(estado: str) -> str:
    return f'<span class="mir-badge mir-{estado}">{estado}</span>'
