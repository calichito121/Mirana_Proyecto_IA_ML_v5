"""Chat directo entre cada paciente y la obstetra (una conversación por paciente).

Seguridad (igual que el resto del sistema, se verifica aquí y no solo en la pantalla):
* una paciente solo puede leer y escribir en SU conversación; la obstetra, en la de cualquiera;
* una paciente siempre escribe como «paciente» y la obstetra como «obstetra» (el emisor no lo elige quien llama);
* si alguien escribe un número de tarjeta, se oculta antes de guardarlo;
* hay un límite de mensajes por paciente en una ventana de tiempo;
* si la paciente describe un signo de alarma, se crea una alerta para la obstetra (la respuesta humana puede tardar).
"""
from __future__ import annotations

import re
from datetime import timedelta

from config import settings
from modules import alertas, conocimiento
from modules.asistente import seguridad_sanitaria
from modules.pasarela import ocultar_tarjetas
from modules.permisos import es_admin, exigir_admin, exigir_propietario_o_admin, exigir_sesion
from modules.seguridad import ErrorValidacion, limpiar_texto

AVISO_URGENCIA_CHAT = (
    "⚠️ **Lo que describes puede ser un signo de alarma.** No esperes la respuesta de la obstetra: acude **ahora** al establecimiento "
    "de salud o servicio de emergencia más cercano, o pide que te acompañen para ir. Tu mensaje ya se envió y **se avisó a la obstetra**, "
    "pero esto **no reemplaza** la atención de urgencia.")

_MARCAS_MD = re.compile(r"([\\`*_{}\[\]()#+\-.!|<>~$&])")


def texto_seguro_markdown(texto: str) -> str:
    """Escapa el formato Markdown de un mensaje ajeno para mostrarlo como texto plano: así no se cuelan imágenes, enlaces con
    texto engañoso ni títulos. Los saltos de línea se conservan."""
    return _MARCAS_MD.sub(r"\\\1", texto or "").replace("\n", "  \n")


def _paciente_activa(conn, paciente_id: int):
    fila = conn.execute("SELECT id, activo, usuario_id FROM pacientes WHERE id=?", (paciente_id,)).fetchone()
    if fila is None:
        raise ErrorValidacion("La paciente indicada no existe.")
    return fila


def enviar(conn, actor: dict, paciente_id: int, texto: str, ahora=None) -> dict:
    """Guarda un mensaje en la conversación de `paciente_id`. Devuelve {'id': ..., 'alarma': bool}."""
    exigir_propietario_o_admin(actor, paciente_id)
    ahora = ahora or settings.ahora_lima()
    emisor = "obstetra" if es_admin(actor) else "paciente"
    crudo = limpiar_texto(texto, 10_000)
    if not crudo:
        raise ErrorValidacion("Escribe un mensaje antes de enviarlo.")
    if len(crudo) > settings.MAX_LONGITUD_MENSAJE:
        raise ErrorValidacion(f"El mensaje es muy largo (máximo {settings.MAX_LONGITUD_MENSAJE} caracteres). Divídelo en partes.")
    paciente = _paciente_activa(conn, paciente_id)
    if not paciente["activo"]:
        raise ErrorValidacion("Esta paciente está desactivada: no se pueden enviar mensajes.")
    if emisor == "obstetra" and paciente["usuario_id"] is None:
        raise ErrorValidacion("Esta paciente no tiene cuenta, así que no vería el mensaje. Contáctala por WhatsApp.")
    if emisor == "paciente":
        desde = (ahora - timedelta(minutes=settings.MENSAJES_VENTANA_MIN)).isoformat(sep=" ")
        recientes = conn.execute("SELECT COUNT(*) FROM mensajes_directos WHERE paciente_id=? AND emisor='paciente' AND creado_en>=?",
                                 (paciente_id, desde)).fetchone()[0]
        if recientes >= settings.MENSAJES_MAX_POR_VENTANA:
            raise ErrorValidacion(f"Enviaste muchos mensajes seguidos. Espera unos minutos para escribir de nuevo "
                                  f"(máximo {settings.MENSAJES_MAX_POR_VENTANA} cada {settings.MENSAJES_VENTANA_MIN} minutos).")
    cur = conn.execute("INSERT INTO mensajes_directos(paciente_id, emisor, texto, creado_en) VALUES (?,?,?,?)",
                       (paciente_id, emisor, ocultar_tarjetas(crudo), ahora.isoformat(sep=" ")))
    alarma = False
    if emisor == "paciente":
        terminos = [t["termino"] for t in conocimiento.listar_terminos_alarma(conn, solo_activos=True)]
        hallados = seguridad_sanitaria.detectar_signos_alarma(crudo, terminos)
        if hallados:
            alertas.crear(conn, "alarma", paciente_id, "[Chat directo] " + crudo, "; ".join(hallados), ahora)
            alarma = True
    return {"id": cur.lastrowid, "alarma": alarma}


def listar(conn, actor: dict, paciente_id: int, limite: int | None = None):
    """Últimos mensajes de la conversación, del más antiguo al más reciente."""
    exigir_propietario_o_admin(actor, paciente_id)
    limite = int(limite or settings.MENSAJES_VISIBLES)
    return conn.execute(
        """SELECT * FROM (SELECT id, emisor, texto, creado_en, leido_en FROM mensajes_directos
                          WHERE paciente_id=? ORDER BY id DESC LIMIT ?) ORDER BY id""", (paciente_id, limite)).fetchall()


def marcar_leidos(conn, actor: dict, paciente_id: int, ahora=None) -> int:
    """Marca como leídos los mensajes de la OTRA persona. Devuelve cuántos eran nuevos."""
    exigir_propietario_o_admin(actor, paciente_id)
    ahora = ahora or settings.ahora_lima()
    del_otro = "paciente" if es_admin(actor) else "obstetra"
    return conn.execute("UPDATE mensajes_directos SET leido_en=? WHERE paciente_id=? AND emisor=? AND leido_en IS NULL",
                        (ahora.isoformat(sep=" "), paciente_id, del_otro)).rowcount


def no_leidos_de_paciente(conn, actor: dict) -> int:
    """Mensajes de la obstetra que la paciente con sesión aún no leyó."""
    exigir_sesion(actor)
    if es_admin(actor) or not actor.get("paciente_id"):
        return 0
    return conn.execute("SELECT COUNT(*) FROM mensajes_directos WHERE paciente_id=? AND emisor='obstetra' AND leido_en IS NULL",
                        (actor["paciente_id"],)).fetchone()[0]


def no_leidos_admin(conn, actor: dict) -> int:
    """Mensajes de pacientes que la obstetra aún no leyó."""
    exigir_admin(actor)
    return conn.execute("SELECT COUNT(*) FROM mensajes_directos WHERE emisor='paciente' AND leido_en IS NULL").fetchone()[0]


def conversaciones(conn, actor: dict):
    """Pacientes activas con cuenta, con mensajes sin leer y hora del último mensaje. Primero las que tienen mensajes nuevos."""
    exigir_admin(actor)
    return conn.execute(
        """SELECT p.id AS paciente_id, p.nombre, p.telefono,
                  (SELECT COUNT(*) FROM mensajes_directos m WHERE m.paciente_id = p.id AND m.emisor='paciente' AND m.leido_en IS NULL) AS sin_leer,
                  (SELECT MAX(m.creado_en) FROM mensajes_directos m WHERE m.paciente_id = p.id) AS ultimo
           FROM pacientes p WHERE p.activo = 1 AND p.usuario_id IS NOT NULL
           ORDER BY sin_leer DESC, ultimo IS NULL, ultimo DESC, p.nombre COLLATE NOCASE""").fetchall()
