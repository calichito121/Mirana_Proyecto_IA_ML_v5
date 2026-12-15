"""Pagos de las citas: adelanto, pago completo, saldo, reembolsos, comprobantes e indicadores de ingresos.

Medios de pago: Yape (QR del consultorio) y transferencia bancaria. El sistema NO puede ver el dinero que entra a la cuenta, por lo que:
  * la paciente paga fuera de la aplicación e INFORMA el código de operación → el pago queda «por verificar»;
  * la obstetra lo compara con su banca/Yape y lo APRUEBA o RECHAZA en el panel → solo al aprobarlo la cita queda confirmada.

Reglas de negocio (todas se calculan en el SERVIDOR; nunca se confía en el monto que envía la pantalla):
  * Al reservar se copia el precio del servicio a la cita y se fija el DEPÓSITO exigido según el riesgo de inasistencia (modules/riesgo.py).
  * Modalidades: «adelanto» (porcentaje del precio), «completo» (todo el precio) y «saldo» (lo que falta después de un adelanto).
  * Un código de operación no puede informarse dos veces (índice único en la base de datos).
  * Cancelación: con al menos HORAS_REEMBOLSO de anticipación se devuelve lo pagado; con menos, el consultorio retiene el adelanto.
    Si cancela el propio consultorio, la devolución es siempre total. La devolución es manual (se registra qué debe devolverse).
  * Seguridad: no se piden ni guardan datos de tarjeta.
"""
from __future__ import annotations

import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta

from config import marca, settings
from database.db import transaccion
from modules import actividad
from modules.permisos import es_admin, exigir_admin, exigir_propietario_o_admin
from modules.seguridad import ErrorValidacion, limpiar_texto

_FMT = "%Y-%m-%d %H:%M:%S"
METODOS = {"yape": "Yape", "transferencia": "Transferencia bancaria", "efectivo_consultorio": "Pago en el consultorio",
           "tarjeta_credito": "Tarjeta de crédito", "tarjeta_debito": "Tarjeta de débito"}  # las tarjetas solo existen en registros antiguos
METODOS_EN_LINEA = ("yape", "transferencia")
ETIQUETA_ESTADO = {"aprobado": "Verificado", "por_verificar": "En verificación", "rechazado": "Rechazado"}
_RE_OPERACION = re.compile(r"^[A-Z0-9\-]{6,20}$")
CONCEPTOS = {"adelanto": "Adelanto", "pago_completo": "Pago completo", "saldo": "Saldo", "reembolso": "Reembolso"}
ESTADOS_ACTIVOS = ("pendiente", "confirmada")
MAX_RECHAZOS_30_MIN = 5


# ---------------------------------------------------------------- dinero
def fmt(centimos: int) -> str:
    return f"{settings.MONEDA} {centimos / 100:,.2f}"


def a_centimos(soles) -> int:
    return round(float(soles) * 100)


# ---------------------------------------------------------------- consultas
def _cita(conn, cita_id: int):
    c = conn.execute("SELECT * FROM citas WHERE id=?", (cita_id,)).fetchone()
    if c is None:
        raise ErrorValidacion("La cita indicada no existe.")
    return c


def totales(conn, cita_id: int) -> dict:
    """Totales en céntimos de una cita: precio, pagado, reembolsado, neto y saldo."""
    c = _cita(conn, cita_id)
    fila = conn.execute(
        """SELECT COALESCE(SUM(CASE WHEN concepto<>'reembolso' THEN monto_centimos END),0) AS pagado,
                  COALESCE(SUM(CASE WHEN concepto='reembolso' THEN monto_centimos END),0) AS reembolsado
           FROM pagos WHERE cita_id=? AND estado='aprobado'""", (cita_id,)).fetchone()
    neto = fila["pagado"] - fila["reembolsado"]
    return {"total": c["precio_centimos"], "pagado": fila["pagado"], "reembolsado": fila["reembolsado"], "neto": neto,
            "saldo": max(c["precio_centimos"] - neto, 0)}


def estado_pago(t: dict) -> str:
    if t["pagado"] == 0:
        return "sin_pago"
    if t["neto"] <= 0:
        return "reembolsado"
    return "pagado" if t["saldo"] == 0 else "adelanto"


ETIQUETA_ESTADO_PAGO = {"sin_pago": "Sin pago", "adelanto": "Adelanto pagado", "pagado": "Pagada", "reembolsado": "Reembolsada"}


def resumen(conn, actor, cita_id: int) -> dict:
    c = _cita(conn, cita_id)
    exigir_propietario_o_admin(actor, c["paciente_id"])
    t = totales(conn, cita_id)
    return {**t, "estado_pago": estado_pago(t), "deposito_pct": c["deposito_pct"]}


def opciones(conn, actor, cita_id: int) -> dict:
    """Qué puede pagar ahora la paciente y por cuánto.

    Devuelve {'modalidades': {'adelanto': c, 'completo': c, 'saldo': c}, 'en_consultorio': bool, 'obligatorio': bool, ...}.
    """
    c = _cita(conn, cita_id)
    exigir_propietario_o_admin(actor, c["paciente_id"])
    t = totales(conn, cita_id)
    vacio = {"modalidades": {}, "en_consultorio": False, "obligatorio": False, "en_verificacion": False, "deposito_pct": c["deposito_pct"], **t}
    if c["estado"] not in ESTADOS_ACTIVOS or t["total"] <= 0 or t["saldo"] <= 0:
        return vacio
    if conn.execute("SELECT 1 FROM pagos WHERE cita_id=? AND estado='por_verificar'", (cita_id,)).fetchone():
        return {**vacio, "en_verificacion": True}  # ya informó un pago: no puede informar otro hasta que la obstetra lo revise
    requerido = round(t["total"] * c["deposito_pct"] / 100)
    if t["neto"] == 0:
        pct = max(c["deposito_pct"], settings.PORCENTAJE_ADELANTO_BASE)
        adelanto = round(t["total"] * pct / 100)
        mods = {"completo": t["total"]}
        if 0 < adelanto < t["total"]:
            mods = {"adelanto": adelanto, **mods}
        return {**vacio, "modalidades": mods, "en_consultorio": c["deposito_pct"] == 0, "obligatorio": requerido > 0,
                "adelanto_pct": pct}
    return {**vacio, "modalidades": {"saldo": t["saldo"]}, "en_consultorio": False, "obligatorio": t["neto"] < requerido}


# ---------------------------------------------------------------- cobro
def _rechazos_recientes(conn, cita_id: int, ahora: datetime) -> int:
    desde = (ahora - timedelta(minutes=30)).strftime(_FMT)
    return conn.execute("SELECT COUNT(*) FROM pagos WHERE cita_id=? AND estado='rechazado' AND creado_en>=?",
                        (cita_id, desde)).fetchone()[0]


def _insertar(conn, cita, concepto, metodo, monto, estado, referencia, detalle, motivo, ahora) -> tuple[int, str]:
    comprobante = f"MIR-{ahora:%Y%m%d}-{secrets.token_hex(3).upper()}"
    cur = conn.execute(
        """INSERT INTO pagos(cita_id, paciente_id, concepto, metodo, monto_centimos, estado, referencia, detalle,
                             motivo_rechazo, comprobante, creado_en) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (cita["id"], cita["paciente_id"], concepto, metodo, monto, estado, referencia, detalle, motivo, comprobante,
         ahora.strftime(_FMT)))
    return cur.lastrowid, comprobante


def reportar_pago(conn, actor, cita_id: int, modalidad: str, metodo: str, codigo_operacion: str, ahora: datetime | None = None) -> dict:
    """La paciente informa un pago hecho por Yape o transferencia. Queda «por verificar» hasta que la obstetra lo apruebe.

    El monto sale del servidor. El horario se mantiene reservado HORAS_VERIFICACION_PAGO mientras la obstetra revisa.
    """
    ahora = ahora or settings.ahora_lima()
    if metodo not in METODOS_EN_LINEA:
        raise ErrorValidacion("Elige Yape o transferencia bancaria.")
    if modalidad not in ("adelanto", "completo", "saldo"):
        raise ErrorValidacion("La modalidad de pago no es válida.")
    codigo = limpiar_texto(codigo_operacion or "", 30).replace(" ", "").upper()
    if not _RE_OPERACION.match(codigo):
        raise ErrorValidacion("Escribe el código de operación tal como aparece en tu comprobante (entre 6 y 20 letras o números).")
    from modules import agenda
    agenda.liberar_retenciones_vencidas(conn, ahora)  # un horario retenido sin pagar a tiempo ya no se puede pagar
    with transaccion(conn):
        cita = _cita(conn, cita_id)
        exigir_propietario_o_admin(actor, cita["paciente_id"])
        if cita["estado"] not in ESTADOS_ACTIVOS:
            raise ErrorValidacion("Esa cita ya no está activa (venció el tiempo para pagar o fue cancelada). Reserva de nuevo.")
        inicio = datetime.strptime(cita["inicio"], _FMT)
        if inicio <= ahora:
            raise ErrorValidacion("No se puede pagar una cita que ya pasó.")
        op = opciones(conn, actor, cita_id)
        if op["en_verificacion"]:
            raise ErrorValidacion("Ya informaste un pago para esta cita: la obstetra lo está verificando.")
        if modalidad not in op["modalidades"]:
            raise ErrorValidacion("Esa modalidad de pago no está disponible para esta cita.")
        if _rechazos_recientes(conn, cita_id, ahora) >= MAX_RECHAZOS_30_MIN:
            raise ErrorValidacion("Se rechazaron varios pagos informados. Escribe a la obstetra por WhatsApp o paga en el consultorio.")
        monto = op["modalidades"][modalidad]  # el monto sale del servidor, no de la pantalla
        concepto = {"adelanto": "adelanto", "completo": "pago_completo", "saldo": "saldo"}[modalidad]
        try:
            pago_id, comprobante = _insertar(conn, cita, concepto, metodo, monto, "por_verificar", codigo,
                                             "Código de operación informado por la paciente", "", ahora)
        except sqlite3.IntegrityError as exc:
            raise ErrorValidacion("Ese código de operación ya fue informado. Revisa que sea el de tu pago.") from exc
        hasta = min(ahora + timedelta(hours=settings.HORAS_VERIFICACION_PAGO), inicio)
        conn.execute("UPDATE citas SET retencion_hasta=?, actualizado_en=? WHERE id=? AND estado='pendiente'",
                     (hasta.strftime(_FMT), ahora.strftime(_FMT), cita_id))
        actividad.registrar(conn, actor["id"], "pago_informado", f"cita_id={cita_id} pago_id={pago_id}", ahora)
    return {"estado": "por_verificar", "pago_id": pago_id, "comprobante": comprobante, "monto": monto, "concepto": concepto,
            "metodo": metodo, "referencia": codigo, "cita_estado": cita["estado"]}


def verificar_pago(conn, actor, pago_id: int, aprobar: bool, motivo: str = "", ahora: datetime | None = None) -> dict:
    """La obstetra aprueba o rechaza un pago informado. Solo al aprobarlo la cita queda confirmada."""
    exigir_admin(actor)
    ahora = ahora or settings.ahora_lima()
    with transaccion(conn):
        g = conn.execute("SELECT * FROM pagos WHERE id=?", (pago_id,)).fetchone()
        if g is None:
            raise ErrorValidacion("El pago indicado no existe.")
        if g["estado"] != "por_verificar":
            raise ErrorValidacion("Ese pago ya fue revisado.")
        cita = _cita(conn, g["cita_id"])
        if aprobar:
            if cita["estado"] not in ESTADOS_ACTIVOS:
                raise ErrorValidacion("La cita ya no está activa (fue cancelada o venció). Rechaza el pago y devuelve el dinero a la paciente.")
            conn.execute("UPDATE pagos SET estado='aprobado', detalle='Verificado por la obstetra' WHERE id=?", (pago_id,))
            conn.execute("UPDATE citas SET estado='confirmada', retencion_hasta=NULL, actualizado_en=? WHERE id=? AND estado='pendiente'",
                         (ahora.strftime(_FMT), cita["id"]))
        else:
            motivo = limpiar_texto(motivo, 120) or "No se encontró el pago con ese código de operación."
            conn.execute("UPDATE pagos SET estado='rechazado', motivo_rechazo=? WHERE id=?", (motivo, pago_id))
            if cita["estado"] == "pendiente":  # tiempo extra para que la paciente corrija el código o vuelva a pagar
                hasta = min(ahora + timedelta(hours=settings.HORAS_REINTENTO_PAGO), datetime.strptime(cita["inicio"], _FMT))
                conn.execute("UPDATE citas SET retencion_hasta=?, actualizado_en=? WHERE id=?", (hasta.strftime(_FMT), ahora.strftime(_FMT), cita["id"]))
        actividad.registrar(conn, actor["id"], "pago_aprobado" if aprobar else "pago_rechazado", f"pago_id={pago_id} cita_id={cita['id']}", ahora)
        t = totales(conn, cita["id"])
    return {"estado": "aprobado" if aprobar else "rechazado", "pago_id": pago_id, "cita_id": cita["id"], "saldo": t["saldo"]}


def pendientes_de_verificar(conn, actor):
    """Pagos informados que esperan la revisión de la obstetra (los más antiguos primero)."""
    exigir_admin(actor)
    return conn.execute(
        """SELECT g.id, g.creado_en, g.metodo, g.concepto, g.monto_centimos, g.referencia, g.comprobante, p.nombre AS paciente, p.telefono,
                  s.nombre AS servicio, c.inicio AS cita_inicio, c.estado AS cita_estado
           FROM pagos g JOIN pacientes p ON p.id=g.paciente_id JOIN citas c ON c.id=g.cita_id JOIN servicios s ON s.id=c.servicio_id
           WHERE g.estado='por_verificar' ORDER BY g.id""").fetchall()


def elegir_pago_en_consultorio(conn, actor, cita_id: int, ahora: datetime | None = None) -> None:
    """La paciente decide pagar en el consultorio (solo si su riesgo de inasistencia es bajo): se quita la retención del horario
    y la cita queda pendiente de confirmación por la obstetra."""
    ahora = ahora or settings.ahora_lima()
    with transaccion(conn):
        cita = _cita(conn, cita_id)
        exigir_propietario_o_admin(actor, cita["paciente_id"])
        if cita["estado"] != "pendiente":
            raise ErrorValidacion("Solo una cita pendiente puede quedar para pago en el consultorio.")
        if cita["deposito_pct"] > 0:
            raise ErrorValidacion("Para esta cita se requiere un adelanto en línea.")
        conn.execute("UPDATE citas SET retencion_hasta=NULL, actualizado_en=? WHERE id=?", (ahora.strftime(_FMT), cita_id))
        actividad.registrar(conn, actor["id"], "pago_en_consultorio_elegido", f"cita_id={cita_id}", ahora)


def registrar_en_consultorio(conn, actor, cita_id: int, monto_centimos: int, metodo: str = "efectivo_consultorio",
                             ahora: datetime | None = None) -> dict:
    """La obstetra registra un pago recibido en persona (efectivo o POS). Solo administradora."""
    exigir_admin(actor)
    ahora = ahora or settings.ahora_lima()
    try:
        monto_centimos = int(monto_centimos)
    except (TypeError, ValueError) as exc:
        raise ErrorValidacion("El monto debe ser un número.") from exc
    with transaccion(conn):
        cita = _cita(conn, cita_id)
        if cita["estado"] not in ESTADOS_ACTIVOS + ("atendida",):
            raise ErrorValidacion("No se puede registrar un pago en una cita cancelada.")
        t = totales(conn, cita_id)
        if not 0 < monto_centimos <= t["saldo"]:
            raise ErrorValidacion(f"El monto debe ser mayor que 0 y no superar el saldo ({fmt(t['saldo'])}).")
        concepto = "pago_completo" if t["neto"] == 0 and monto_centimos >= t["total"] else "adelanto" if t["neto"] == 0 else "saldo"
        pago_id, comprobante = _insertar(conn, cita, concepto, metodo if metodo in METODOS else "efectivo_consultorio", monto_centimos,
                                         "aprobado", f"CAJA-{secrets.token_hex(4).upper()}", "Registrado en el consultorio", "", ahora)
        if cita["estado"] == "pendiente":
            conn.execute("UPDATE citas SET estado='confirmada', retencion_hasta=NULL, actualizado_en=? WHERE id=?",
                         (ahora.strftime(_FMT), cita_id))
        actividad.registrar(conn, actor["id"], "pago_en_consultorio", f"cita_id={cita_id} pago_id={pago_id}", ahora)
    return {"pago_id": pago_id, "comprobante": comprobante, "monto": monto_centimos, "saldo": totales(conn, cita_id)["saldo"]}


def reembolsar_por_cancelacion(conn, cita, ahora: datetime, por_consultorio: bool) -> dict:
    """Aplica la política de cancelación. Se llama DENTRO de la transacción de `citas.cancelar`.

    Devuelve {'reembolsado': c, 'retenido': c}. La devolución del dinero es MANUAL: aquí solo se registra cuánto debe devolverse.
    """
    t = totales(conn, cita["id"])
    if t["neto"] <= 0:
        return {"reembolsado": 0, "retenido": 0}
    horas = (datetime.strptime(cita["inicio"], _FMT) - ahora).total_seconds() / 3600
    if not (por_consultorio or horas >= settings.HORAS_REEMBOLSO):
        return {"reembolsado": 0, "retenido": t["neto"]}
    ultimo = conn.execute("SELECT * FROM pagos WHERE cita_id=? AND estado='aprobado' AND concepto<>'reembolso' ORDER BY id DESC LIMIT 1",
                          (cita["id"],)).fetchone()
    detalle = "Devolver por el mismo medio de pago (manual)" if ultimo["metodo"] in METODOS_EN_LINEA else "Devolución en el consultorio"
    _insertar(conn, cita, "reembolso", ultimo["metodo"], t["neto"], "aprobado", f"DEV-{secrets.token_hex(3).upper()}", detalle, "", ahora)
    return {"reembolsado": t["neto"], "retenido": 0}


# ---------------------------------------------------------------- historial, comprobantes, indicadores
def historial(conn, actor, paciente_id: int):
    exigir_propietario_o_admin(actor, paciente_id)
    return conn.execute(
        """SELECT g.*, s.nombre AS servicio, c.inicio AS cita_inicio FROM pagos g
           JOIN citas c ON c.id=g.cita_id JOIN servicios s ON s.id=c.servicio_id
           WHERE g.paciente_id=? ORDER BY g.id DESC""", (paciente_id,)).fetchall()


def listar(conn, actor, desde: date, hasta: date):
    exigir_admin(actor)
    return conn.execute(
        """SELECT g.*, p.nombre AS paciente, s.nombre AS servicio FROM pagos g
           JOIN pacientes p ON p.id=g.paciente_id JOIN citas c ON c.id=g.cita_id JOIN servicios s ON s.id=c.servicio_id
           WHERE date(g.creado_en) BETWEEN ? AND ? ORDER BY g.id DESC""", (desde.isoformat(), hasta.isoformat())).fetchall()


def comprobante_texto(conn, actor, pago_id: int) -> str:
    g = conn.execute(
        """SELECT g.*, p.nombre AS paciente, s.nombre AS servicio, c.inicio AS cita_inicio FROM pagos g
           JOIN pacientes p ON p.id=g.paciente_id JOIN citas c ON c.id=g.cita_id JOIN servicios s ON s.id=c.servicio_id
           WHERE g.id=?""", (pago_id,)).fetchone()
    if g is None:
        raise ErrorValidacion("El pago indicado no existe.")
    exigir_propietario_o_admin(actor, g["paciente_id"])
    return "\n".join([
        "COMPROBANTE DE PAGO", f"{marca.NOMBRE_MARCA} · {marca.RAZON_SOCIAL}", "-" * 40,
        f"N.°: {g['comprobante']}", f"Fecha: {g['creado_en']}", f"Paciente: {g['paciente']}",
        f"Servicio: {g['servicio']} ({g['cita_inicio'][:16]})", f"Concepto: {CONCEPTOS[g['concepto']]}",
        f"Método: {METODOS[g['metodo']]} {g['detalle']}".strip(), f"Monto: {fmt(g['monto_centimos'])}",
        f"Estado: {ETIQUETA_ESTADO.get(g['estado'], g['estado'])}", f"Referencia: {g['referencia']}", "-" * 40,
        "Este comprobante interno NO reemplaza la boleta ni la factura electrónica (SUNAT)."])


def indicadores(conn, actor, desde: date, hasta: date, ahora: datetime | None = None) -> dict:
    """Panel de ingresos para la obstetra (en céntimos)."""
    exigir_admin(actor)
    ahora = ahora or settings.ahora_lima()
    rango = (desde.isoformat(), hasta.isoformat())
    q = lambda sql, *a: conn.execute(sql, a).fetchall()  # noqa: E731
    cobrado = q("SELECT COALESCE(SUM(monto_centimos),0) AS m FROM pagos WHERE estado='aprobado' AND concepto<>'reembolso' AND date(creado_en) BETWEEN ? AND ?", *rango)[0]["m"]
    reemb = q("SELECT COALESCE(SUM(monto_centimos),0) AS m FROM pagos WHERE estado='aprobado' AND concepto='reembolso' AND date(creado_en) BETWEEN ? AND ?", *rango)[0]["m"]
    por_metodo = {r["metodo"]: r["m"] for r in q("SELECT metodo, SUM(monto_centimos) AS m FROM pagos WHERE estado='aprobado' AND concepto<>'reembolso' AND date(creado_en) BETWEEN ? AND ? GROUP BY metodo", *rango)}
    por_concepto = {r["concepto"]: r["m"] for r in q("SELECT concepto, SUM(monto_centimos) AS m FROM pagos WHERE estado='aprobado' AND concepto<>'reembolso' AND date(creado_en) BETWEEN ? AND ? GROUP BY concepto", *rango)}
    n_ok = q("SELECT COUNT(*) AS n FROM pagos WHERE estado='aprobado' AND concepto<>'reembolso' AND date(creado_en) BETWEEN ? AND ?", *rango)[0]["n"]
    n_rech = q("SELECT COUNT(*) AS n FROM pagos WHERE estado='rechazado' AND date(creado_en) BETWEEN ? AND ?", *rango)[0]["n"]
    ver = q("SELECT COUNT(*) AS n, COALESCE(SUM(monto_centimos),0) AS m FROM pagos WHERE estado='por_verificar'")[0]
    por_cobrar = 0
    for c in q("SELECT id, precio_centimos FROM citas WHERE estado IN ('pendiente','confirmada') AND inicio>?", ahora.strftime(_FMT)):
        por_cobrar += totales(conn, c["id"])["saldo"]
    retenido = 0
    for c in q("SELECT id FROM citas WHERE asistencia='no_asistio'"):
        retenido += max(totales(conn, c["id"])["neto"], 0)
    return {"cobrado": cobrado, "reembolsado": reemb, "neto": cobrado - reemb, "por_metodo": por_metodo, "por_concepto": por_concepto,
            "pagos_aprobados": n_ok, "pagos_rechazados": n_rech, "por_cobrar_citas_futuras": por_cobrar,
            "retenido_por_inasistencias": retenido, "pagos_por_verificar": ver["n"], "monto_por_verificar": ver["m"]}
