"""HTML de la portada pública (diseño sobrio y profesional). Son funciones puras: devuelven texto HTML sin depender de Streamlit.

IMPORTANTE: Streamlit procesa el HTML con Markdown; por eso el contenido HTML se genera en UNA sola línea (sin sangrías ni líneas en blanco).
"""
from __future__ import annotations

import html

from config import marca
from ui import ilustraciones

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap');
:root { --azul:#0B3C49; --teal:#0F766E; --teal2:#14918A; --teal-claro:#E7F3F2; --fondo:#F5F8F9; --texto:#1F2D3A; --suave:#5B6B79; --borde:#DCE6EA; --wa:#1FAF5A; }
html, body, [class*="css"], .stApp { font-family:'Inter','Segoe UI',system-ui,sans-serif; color:var(--texto); }
.stApp { background:#FFFFFF; }
h1, h2, h3 { font-family:'Playfair Display', Georgia, serif; }
.fl-barra { display:flex; align-items:center; justify-content:space-between; gap:16px; padding:.4rem 0 1rem 0; border-bottom:1px solid var(--borde); margin-bottom:1.3rem; }
.fl-marca { display:flex; align-items:center; gap:.7rem; font-weight:700; color:var(--azul); line-height:1.15; }
.fl-marca img { width:44px; height:44px; } .fl-marca small { display:block; font-weight:500; font-size:.76rem; color:var(--suave); }
.fl-menu { display:flex; gap:1.4rem; font-size:.93rem; font-weight:500; } .fl-menu a { white-space:nowrap; color:var(--texto) !important; text-decoration:none !important; } .fl-menu a:hover { color:var(--teal) !important; }
.fl-btn { white-space:nowrap; display:inline-flex; align-items:center; gap:.5rem; padding:.72rem 1.35rem; border-radius:10px; font-weight:600; font-size:.95rem; text-decoration:none !important; transition:transform .15s, box-shadow .15s; }
.fl-btn:hover { transform:translateY(-1px); box-shadow:0 8px 18px rgba(11,60,73,.16); }
.fl-btn-wa { background:var(--wa); color:#fff !important; } .fl-btn-rosa, .fl-btn-pri { background:var(--teal); color:#fff !important; }
.fl-btn-sec { background:#fff; color:var(--azul) !important; border:1.5px solid var(--azul); }
.fl-hero { display:grid; grid-template-columns:1.15fr .85fr; gap:2.4rem; align-items:center; background:linear-gradient(135deg,#EEF7F6 0%,#F7FAFB 100%); border:1px solid var(--borde); border-radius:22px; padding:2.8rem 2.6rem; }
.fl-eyebrow { display:inline-block; color:var(--teal); font-weight:600; font-size:.82rem; letter-spacing:.09em; text-transform:uppercase; }
.fl-hero h1 { font-size:2.7rem; line-height:1.12; margin:.7rem 0 1rem 0; color:var(--azul); font-weight:700; }
.fl-hero p { color:#42525F; font-size:1.07rem; line-height:1.7; margin:0 0 1.5rem 0; max-width:34rem; }
.fl-acciones { display:flex; flex-wrap:wrap; gap:.8rem; }
.fl-retrato-wrap { position:relative; max-width:360px; margin:0 auto; }
.fl-retrato-wrap img.fl-retrato { width:100%; aspect-ratio:1/1; object-fit:cover; border-radius:50%; border:8px solid #fff; box-shadow:0 22px 50px rgba(11,60,73,.22); display:block; }
.fl-ficha { position:absolute; left:-8%; bottom:4%; background:#fff; border-radius:14px; padding:.7rem 1rem; box-shadow:0 12px 30px rgba(11,60,73,.18); font-size:.85rem; line-height:1.3; }
.fl-ficha b { display:block; color:var(--azul); } .fl-ficha span { color:var(--suave); }
.fl-chip-ia { position:absolute; right:-6%; top:8%; background:var(--azul); color:#fff; border-radius:999px; padding:.5rem 1rem; font-size:.82rem; font-weight:600; box-shadow:0 12px 26px rgba(11,60,73,.28); }
.fl-confianza { display:grid; grid-template-columns:repeat(4,1fr); gap:1rem; margin:1.2rem 0 0 0; }
.fl-conf { display:flex; gap:.8rem; align-items:center; padding:1rem 1.1rem; border:1px solid var(--borde); border-radius:14px; background:#fff; }
.fl-conf svg { flex:0 0 auto; } .fl-conf b { display:block; font-size:.94rem; color:var(--azul); } .fl-conf small { color:var(--suave); }
.fl-seccion { margin:3.4rem 0 0 0; }
.fl-seccion > h2 { font-size:2rem; font-weight:700; color:var(--azul); margin:0 0 .4rem 0; }
.fl-seccion > p.fl-lead { color:var(--suave); margin:0 0 1.4rem 0; font-size:1.02rem; max-width:44rem; line-height:1.6; }
.fl-dos { display:grid; grid-template-columns:1.1fr .9fr; gap:1.6rem; align-items:start; }
.fl-texto { color:#3E4E5B; line-height:1.8; font-size:1.02rem; }
.fl-chips { display:flex; flex-wrap:wrap; gap:.5rem; margin-top:1rem; } .fl-chip { background:var(--teal-claro); color:var(--teal); font-weight:600; font-size:.86rem; padding:.4rem .9rem; border-radius:999px; }
.fl-mv { background:#fff; border:1px solid var(--borde); border-left:5px solid var(--teal); border-radius:14px; padding:1.2rem 1.3rem; margin-bottom:1rem; }
.fl-mv h3 { margin:0 0 .4rem 0; font-size:1.2rem; color:var(--azul); } .fl-mv p { margin:0; color:#42525F; line-height:1.65; font-size:.97rem; }
.fl-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(240px,1fr)); gap:1.1rem; }
.fl-card { background:#fff; border:1px solid var(--borde); border-radius:16px; padding:1.4rem; transition:box-shadow .18s, transform .18s; }
.fl-card:hover { box-shadow:0 14px 30px rgba(11,60,73,.12); transform:translateY(-3px); }
.fl-card h3 { font-family:'Inter',sans-serif; font-size:1.04rem; margin:.9rem 0 .35rem 0; color:var(--azul); font-weight:700; } .fl-card p { margin:0; color:var(--suave); font-size:.93rem; line-height:1.55; }
.fl-ia { background:var(--azul); color:#fff; border-radius:22px; padding:2.4rem; display:grid; grid-template-columns:1.1fr .9fr; gap:2rem; align-items:center; }
.fl-ia h2 { color:#fff !important; font-size:2rem; margin:.3rem 0 .6rem 0; } .fl-ia p { color:#CFE3E6; line-height:1.7; margin:0 0 1rem 0; }
.fl-ia .fl-eyebrow { color:#7FD6CF; }
.fl-lista { list-style:none; padding:0; margin:0 0 1rem 0; display:grid; gap:.55rem; } .fl-lista li { color:#E6F1F3; padding-left:1.6rem; position:relative; font-size:.97rem; }
.fl-lista li::before { content:"✓"; position:absolute; left:0; color:#7FD6CF; font-weight:700; }
.fl-nota-ia { font-size:.84rem; color:#BFD6DA; background:rgba(255,255,255,.08); border-radius:12px; padding:.7rem .9rem; }
.fl-chat { background:#fff; border-radius:18px; padding:1rem; box-shadow:0 18px 40px rgba(0,0,0,.25); }
.fl-chat-cab { display:flex; align-items:center; gap:.6rem; padding-bottom:.7rem; border-bottom:1px solid var(--borde); margin-bottom:.8rem; color:var(--azul); font-weight:700; } .fl-chat-cab small { color:var(--suave); font-weight:500; }
.fl-b { max-width:86%; padding:.6rem .85rem; border-radius:14px; font-size:.88rem; line-height:1.4; margin:.4rem 0; color:var(--texto); }
.fl-b.ia { background:var(--teal-claro); border-bottom-left-radius:4px; } .fl-b.yo { background:var(--teal); color:#fff; margin-left:auto; border-bottom-right-radius:4px; }
.fl-ej { font-size:.74rem; color:var(--suave); text-align:center; margin-top:.5rem; }
.fl-pasos { display:grid; grid-template-columns:repeat(3,1fr); gap:1.1rem; }
.fl-paso { background:var(--fondo); border:1px solid var(--borde); border-radius:16px; padding:1.4rem; } .fl-paso i { font-style:normal; display:inline-flex; width:38px; height:38px; border-radius:50%; background:var(--teal); color:#fff; align-items:center; justify-content:center; font-weight:700; }
.fl-paso h3 { font-family:'Inter',sans-serif; font-size:1.02rem; margin:.8rem 0 .3rem 0; color:var(--azul); } .fl-paso p { margin:0; color:var(--suave); font-size:.93rem; line-height:1.55; }
.fl-donde { display:grid; grid-template-columns:1fr 1fr; gap:1.4rem; }
.fl-caja { background:#fff; border:1px solid var(--borde); border-radius:16px; padding:1.5rem; } .fl-caja h3 { font-family:'Inter',sans-serif; margin:0 0 .8rem 0; color:var(--azul); font-size:1.05rem; }
.fl-hora { display:flex; justify-content:space-between; padding:.45rem 0; border-bottom:1px dashed var(--borde); font-size:.95rem; } .fl-hora:last-child { border-bottom:none; } .fl-hora span { color:var(--suave); }
.fl-edu { background:#fff; border:1px solid var(--borde); border-radius:16px; padding:1.2rem; } .fl-edu .fl-portada { font-size:1.6rem; margin-bottom:.4rem; }
.fl-edu h3 { font-family:'Inter',sans-serif; margin:0 0 .3rem 0; font-size:1rem; color:var(--azul); } .fl-edu p { margin:0; color:var(--suave); font-size:.92rem; line-height:1.5; }
.fl-anuncios { display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:1rem; margin-bottom:1rem; }
.fl-anuncio { border-radius:14px; padding:1rem 1.2rem; display:flex; gap:1rem; align-items:center; background:var(--teal-claro); border:1px solid #CBE5E2; }
.fl-anuncio span { font-size:1.8rem; } .fl-anuncio b { display:block; color:var(--azul); } .fl-anuncio small { color:#42525F; }
.fl-faq details { background:#fff; border:1px solid var(--borde); border-radius:12px; padding:1rem 1.2rem; margin-bottom:.6rem; } .fl-faq summary { cursor:pointer; font-weight:600; color:var(--azul); } .fl-faq p { margin:.6rem 0 0 0; color:#42525F; line-height:1.6; font-size:.95rem; }
.fl-contacto { background:linear-gradient(135deg,#EEF7F6,#F7FAFB); border:1px solid var(--borde); border-radius:22px; padding:2.2rem; display:grid; grid-template-columns:1.2fr .8fr; gap:1.4rem; align-items:center; }
.fl-contacto h2 { margin:0 0 .4rem 0; color:var(--azul); font-size:1.8rem; } .fl-contacto p { margin:0 0 1rem 0; color:#42525F; line-height:1.6; } .fl-tel { font-size:1.6rem; font-weight:700; color:var(--azul); }
.fl-pie { margin-top:3rem; background:var(--azul); color:#CFE3E6; border-radius:18px; padding:1.6rem 2rem; font-size:.88rem; line-height:1.7; } .fl-pie b { color:#fff; }
.fl-perfil { display:flex; align-items:center; gap:.8rem; background:#fff; border:1px solid var(--borde); border-radius:14px; padding:.6rem 1rem .6rem .6rem; }
.fl-perfil img { width:58px; height:58px; border-radius:50%; object-fit:cover; border:3px solid var(--teal-claro); } .fl-perfil b { display:block; color:var(--azul); } .fl-perfil small { color:var(--suave); }
@media (max-width: 820px) {
  .fl-hero, .fl-dos, .fl-ia, .fl-contacto, .fl-donde, .fl-pasos { grid-template-columns:1fr; } .fl-hero { padding:1.6rem; } .fl-hero h1 { font-size:2rem; }
  .fl-confianza { grid-template-columns:1fr 1fr; } .fl-menu { display:none; } .fl-ficha { left:0; } .fl-chip-ia { right:0; } .fl-barra .fl-solo-pc { display:none; } .fl-seccion > h2 { font-size:1.6rem; }
}
"""


def _e(t) -> str:
    return html.escape(str(t), quote=True)


def _limpio(partes: list[str]) -> str:
    return "".join(p.strip() for p in partes if p)


def _boton_wa(texto: str = "Escríbeme por WhatsApp", extra: str = "") -> str:
    link = marca.whatsapp_link()
    extra_html = f' <span class="fl-solo-pc">{_e(extra)}</span>' if extra else ""
    return (f'<a class="fl-btn fl-btn-wa" href="{_e(link)}" target="_blank" rel="noopener noreferrer">💬 <span>{_e(texto)}</span>{extra_html}</a>' if link else "")


def _ico(nombre: str) -> str:
    return ilustraciones.icono(nombre, 44)


def cabecera_y_hero(logo_b64: str, foto_b64: str = "") -> str:
    logo = f'<img alt="Logo" src="data:image/png;base64,{logo_b64}"/>' if logo_b64 else ""
    foto = (f'<div class="fl-retrato-wrap"><img class="fl-retrato" alt="{_e(marca.NOMBRE_MARCA)}" src="data:image/webp;base64,{foto_b64}"/>'
            f'<div class="fl-chip-ia">🤖 {_e(marca.NOMBRE_IA)} · IA 24 h</div>'
            f'<div class="fl-ficha"><b>{_e(marca.NOMBRE_MARCA)}</b><span>{_e(marca.ETIQUETA)}</span></div></div>') if foto_b64 else f'<div class="fl-retrato-wrap">{ilustraciones.hero()}</div>'
    return _limpio([
        f'<div class="fl-barra" id="inicio"><div class="fl-marca">{logo}<div>{_e(marca.NOMBRE_MARCA)}<small>{_e(marca.ETIQUETA)}</small></div></div>',
        '<div class="fl-menu"><a href="#conocenos">Conócenos</a><a href="#servicios">Servicios</a><a href="#miraia">miraIA</a><a href="#donde">Dónde queda</a><a href="#contacto">Contacto</a></div>',
        _boton_wa("WhatsApp", marca.whatsapp_visible()), '</div>',
        '<div class="fl-hero"><div>', f'<span class="fl-eyebrow">Obstetricia · {_e(marca.UBICACION)}</span>',
        f'<h1>{_e(marca.TITULAR)}</h1>', f'<p>{_e(marca.SUBTITULO)}</p>',
        '<div class="fl-acciones"><a class="fl-btn fl-btn-pri" href="#acceso">Agendar mi cita</a><a class="fl-btn fl-btn-sec" href="#miraia">Conocer a miraIA</a></div></div>',
        foto, '</div>',
        '<div class="fl-confianza">',
        f'<div class="fl-conf">{_ico("embarazo")}<div><b>Atención cercana</b><small>Sin juicios y sin tabúes</small></div></div>',
        f'<div class="fl-conf">{_ico("robot")}<div><b>{_e(marca.NOMBRE_IA)}, asistente con IA</b><small>Te atiende las 24 horas</small></div></div>',
        f'<div class="fl-conf">{_ico("chequeo")}<div><b>Reserva en línea</b><small>Elige tu horario libre</small></div></div>',
        f'<div class="fl-conf">{_ico("salud_sexual")}<div><b>Paga con Yape o transferencia</b><small>Verificamos tu pago y confirmamos</small></div></div></div>',
        '<div id="acceso"></div>',
    ])


def seccion_asistente_ia() -> str:
    ia = _e(marca.NOMBRE_IA)
    return _limpio([
        f'<div class="fl-seccion" id="miraia"><div class="fl-ia"><div><span class="fl-eyebrow">Inteligencia artificial</span><h2>Conoce a {ia}</h2>',
        f'<p>{ia} es mi asistente virtual con inteligencia artificial. Conversa contigo como por WhatsApp, entiende cómo escribes —incluso con errores de ortografía— y siempre te pide confirmar antes de registrar algo.</p>',
        '<ul class="fl-lista"><li>Reserva, reprograma y cancela tus citas</li><li>Te guía para pagar con Yape o transferencia</li><li>Responde dudas frecuentes sobre servicios, precios y horarios</li>',
        '<li>Detecta signos de alarma y te avisa que busques atención urgente</li></ul>',
        '<div class="fl-nota-ia">Es un asistente automático: <b>no diagnostica, no receta ni indica tratamientos</b>. Las consultas sensibles las revisa la obstetra.</div></div>',
        f'<div><div class="fl-chat"><div class="fl-chat-cab">🤖 <div>{ia}<br><small>Asistente virtual de {_e(marca.NOMBRE_CORTO)}</small></div></div>',
        f'<div class="fl-b ia">Hola 👋 Soy {ia}. ¿En qué te ayudo?</div><div class="fl-b yo">Quiero una cita de control prenatal el viernes</div>',
        '<div class="fl-b ia">Tengo libre a las 10:30 y a las 11:00. ¿Cuál prefieres?</div><div class="fl-b yo">10:30</div>',
        '<div class="fl-b ia">Anotado. Para confirmar tu cita, paga tu adelanto con Yape o transferencia y escríbeme el número de operación.</div>',
        '<div class="fl-ej">Ejemplo ilustrativo de conversación</div></div></div></div></div>',
    ])


def bloque_contenido(educativos: list[dict], anuncios: list[dict], titulo: str = "Para ti") -> str:
    """Anuncios y tarjetas educativas (se usa también en el inicio de la paciente)."""
    ads = "".join(f'<div class="fl-anuncio"><span>{_e(a["etiqueta"])}</span><div><b>{_e(a["titulo"])}</b><small>{_e(a["resumen"])}</small></div></div>' for a in anuncios)
    edu = "".join(f'<div class="fl-edu"><div class="fl-portada">{_e(c["etiqueta"])}</div><h3>{_e(c["titulo"])}</h3><p>{_e(c["resumen"])}</p></div>' for c in educativos)
    if not (ads or edu):
        return ""
    return _limpio([f'<div class="fl-seccion"><h2>{_e(titulo)}</h2>', f'<div class="fl-anuncios">{ads}</div>' if ads else "", f'<div class="fl-grid">{edu}</div>' if edu else "", '</div>'])


def resto(servicios: list[dict], educativos: list[dict], anuncios: list[dict], logo_b64: str, foto_b64: str = "",
          horario: list | None = None, preguntas: list[dict] | None = None) -> str:
    chips = "".join(f'<span class="fl-chip">{_e(x)}</span>' for x in marca.ESPECIALIDADES)
    tarjetas = "".join(f'<div class="fl-card">{ilustraciones.icono_para_servicio(s["nombre"])}<h3>{_e(s["nombre"])}</h3><p>{_e(s["descripcion"])}</p></div>' for s in servicios)
    pasos = "".join(f'<div class="fl-paso"><i>{i}</i><h3>{_e(t)}</h3><p>{_e(d)}</p></div>' for i, (t, d) in enumerate([
        ("Elige tu horario", f"Reserva en la página o conversa con {marca.NOMBRE_IA}. Verás solo los horarios libres."),
        ("Paga tu adelanto", "Con Yape (QR) o transferencia bancaria. Luego escribe el número de operación."),
        ("Te confirmamos", "La obstetra verifica tu pago y confirma tu cita. Verás el estado en tu cuenta.")], 1))
    horas = "".join(f'<div class="fl-hora"><b>{_e(d.capitalize())}</b><span>{_e(" y ".join(r))}</span></div>' for d, r in (horario or [])) or '<div class="fl-hora"><span>Consulta el horario por WhatsApp.</span></div>'
    direc = marca.direccion()
    donde = _limpio([
        '<div class="fl-seccion" id="donde"><h2>Dónde queda</h2><p class="fl-lead">Atendemos con cita previa. Te esperamos en un consultorio cómodo y seguro.</p><div class="fl-donde">',
        f'<div class="fl-caja"><h3>📍 Ubicación</h3><p style="margin:0 0 .4rem 0"><b>{_e(direc or marca.UBICACION)}</b></p>',
        f'<p style="margin:0 0 1rem 0;color:var(--suave)">{_e(marca.UBICACION) if direc else "Te confirmamos la dirección exacta al agendar tu cita."}</p>',
        f'<a class="fl-btn fl-btn-sec" href="{_e(marca.mapa_link())}" target="_blank" rel="noopener noreferrer">Cómo llegar</a></div>',
        f'<div class="fl-caja"><h3>🕘 Horario de atención</h3>{horas}</div></div></div>',
    ])
    faq = ""
    if preguntas:
        faq = _limpio(['<div class="fl-seccion"><h2>Preguntas frecuentes</h2><div class="fl-faq">',
                       "".join(f'<details><summary>{_e(q["pregunta"])}</summary><p>{_e(q["respuesta"])}</p></details>' for q in preguntas), '</div></div>'])
    tel = marca.whatsapp_visible()
    contacto = _limpio([
        '<div class="fl-seccion" id="contacto"><div class="fl-contacto"><div><h2>Agenda tu cita</h2>',
        f'<p>Reserva en línea con {_e(marca.NOMBRE_IA)} o escríbeme por WhatsApp y coordinamos juntas.</p>', _boton_wa("Agendar por WhatsApp"), '</div>',
        f'<div><div class="fl-tel">{_e(tel)}</div><p style="margin-top:.5rem;color:var(--suave)">WhatsApp · {_e(marca.UBICACION)}</p>',
        f'<p style="margin:0"><a href="{_e(marca.INSTAGRAM)}" target="_blank" rel="noopener noreferrer" style="color:var(--teal);font-weight:600">Instagram @obstetra_sandy</a></p></div></div></div>',
    ]) if marca.whatsapp_link() else ""
    return _limpio([
        f'<div class="fl-seccion" id="conocenos"><h2>Conócenos</h2><div class="fl-dos"><div><p class="fl-texto">{_e(marca.SOBRE_MI)}</p><div class="fl-chips">{chips}</div></div>',
        f'<div><div class="fl-mv"><h3>Misión</h3><p>{_e(marca.MISION)}</p></div><div class="fl-mv"><h3>Visión</h3><p>{_e(marca.VISION)}</p></div></div></div></div>',
        f'<div class="fl-seccion" id="servicios"><h2>Servicios</h2><p class="fl-lead">Acompañamiento en cada etapa de tu vida como mujer.</p><div class="fl-grid">{tarjetas}</div></div>',
        seccion_asistente_ia(),
        f'<div class="fl-seccion"><h2>Cómo agendar</h2><p class="fl-lead">Tres pasos simples.</p><div class="fl-pasos">{pasos}</div></div>',
        donde, bloque_contenido(educativos, anuncios, "Educación y prevención") if (educativos or anuncios) else "", faq, contacto,
        f'<div class="fl-pie"><b>{_e(marca.NOMBRE_MARCA)}</b> · {_e(marca.RAZON_SOCIAL)} · {_e(marca.UBICACION)}<br>Este sitio no reemplaza una consulta médica. Ante una urgencia, acude al servicio de emergencia más cercano.</div>',
    ])
