"""Pacientes y actividad de EJEMPLO para poblar el panel (citas, pagos, consultas a miraIA y alertas).

Todo queda MARCADO como sintético en la base (pacientes.es_sintetico = 1; se ve en la columna «Sintética» del panel de pacientes) y los
correos usan el dominio reservado example.com, que nunca pertenece a una persona real. No son usuarias reales ni deben presentarse como tales.

Uso desde terminal:  python -m database.ejemplos   (escribe credenciales_ejemplo.csv, que NO se sube a GitHub)
"""
from __future__ import annotations

import random
import secrets
import unicodedata
from datetime import datetime, timedelta

from config import settings
from modules import actividad, auth, pagos
from modules.permisos import exigir_admin
from modules.seguridad import ErrorValidacion

NOMBRES = ["María", "Rosa", "Carmen", "Lucía", "Ana", "Luz", "Sofía", "Elena", "Paola", "Daniela", "Karen", "Milagros", "Yesenia", "Jhoselyn", "Flor",
           "Jimena", "Gabriela", "Valeria", "Camila", "Andrea", "Fiorella", "Rocío", "Mariela", "Lizbeth", "Noemí", "Ximena", "Diana", "Patricia",
           "Vanessa", "Katherine", "Brenda", "Pamela", "Claudia", "Ingrid", "Yolanda", "Nataly", "Silvia", "Teresa", "Isabel", "Verónica", "Liliana",
           "Marisol", "Araceli", "Giuliana", "Alexandra", "Cinthia", "Shirley", "Melany"]
APELLIDOS = ["Quispe", "Flores", "Huamán", "Rojas", "Mendoza", "Torres", "Vargas", "Castillo", "Ramos", "Salazar", "Chávez", "Gutiérrez", "Condori",
             "Paredes", "Cárdenas", "Navarro", "Espinoza", "Ríos", "Medina", "Aguilar", "Herrera", "Silva", "Vega", "Campos", "Cruz", "Soto", "Peña",
             "Delgado", "Ccori", "Mamani", "Tapia", "Zevallos"]
INTENCIONES_PESO = [("reservar_cita", 20), ("consultar_servicios", 14), ("consultar_horarios", 12), ("consultar_precios", 9), ("consultar_mis_citas", 9),
                    ("pagar", 8), ("preparacion_consulta", 6), ("pregunta_frecuente", 6), ("reprogramar_cita", 4), ("cancelar_cita", 4),
                    ("consultar_pagos", 3), ("saludo_despedida", 5)]
ALERTAS = [("revision", "¿Qué medicamento puedo tomar para las náuseas del embarazo?", ""), ("revision", "¿Me puede interpretar mis resultados de laboratorio?", ""),
           ("revision", "Tengo ardor al orinar, ¿qué será?", ""), ("revision", "¿Es normal este flujo con picazón?", ""),
           ("revision", "Quiero que la obstetra me llame por una duda de salud", ""), ("revision", "¿Puedo tomar paracetamol estando embarazada?", ""),
           ("alarma", "Tengo sangrado y dolor fuerte de barriga", "sangrado; dolor fuerte de barriga"), ("alarma", "Mi bebé casi no se mueve hoy", "casi no se mueve"),
           ("alarma", "Tengo mucho dolor de cabeza y veo borroso", "borroso")]


def _slug(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", t.lower()) if c.isalpha() and ord(c) < 128)


def _slots(rng: random.Random, dia) -> str | None:
    """Un horario dentro de la atención habitual (lun-jue mañana y tarde, vie mañana, sáb hasta el mediodía)."""
    wd = dia.weekday()
    if wd == 6:
        return None
    rangos = [(9, 13), (15, 18)] if wd < 4 else [(9, 13)] if wd == 4 else [(9, 12)]
    h, m = rng.choice([(h, m) for ini, fin in rangos for h in range(ini, fin) for m in (0, 30)])
    return f"{dia} {h:02d}:{m:02d}:00"


def cargar_ejemplos(conn, admin, cantidad: int = 48, ahora: datetime | None = None, semilla: int = 2026) -> list[dict]:
    """Crea `cantidad` pacientes de ejemplo con cuenta, citas, pagos, consultas a miraIA y alertas. Devuelve [{nombre, correo, clave}]."""
    exigir_admin(admin)
    if conn.execute("SELECT COUNT(*) FROM pacientes WHERE es_sintetico=1").fetchone()[0]:
        raise ErrorValidacion("Ya hay pacientes de ejemplo cargadas.")
    ahora = ahora or settings.ahora_lima()
    rng = random.Random(semilla)
    servs = conn.execute("SELECT id, duracion_min, precio_centimos FROM servicios WHERE activo=1").fetchall()
    if not servs:
        raise ErrorValidacion("Primero define al menos un servicio activo.")
    fmt = "%Y-%m-%d %H:%M:%S"
    creadas, pacientes_ids, usados, ver_pendientes = [], [], set(), 0
    for i in range(min(cantidad, len(NOMBRES))):
        ap1, ap2 = APELLIDOS[(i * 5) % len(APELLIDOS)], APELLIDOS[(i * 7 + 3) % len(APELLIDOS)]
        nombre, correo = f"{NOMBRES[i]} {ap1} {ap2}", f"{_slug(NOMBRES[i])}.{_slug(ap1)}{i + 1}@example.com"
        clave, tel = secrets.token_urlsafe(9) + "a1", "9" + "".join(rng.choice("0123456789") for _ in range(8))
        ids = auth.registrar_paciente(conn, nombre, correo, tel, clave, True, ahora - timedelta(days=rng.randint(15, 130)))
        conn.execute("UPDATE pacientes SET es_sintetico=1 WHERE id=?", (ids["paciente_id"],))
        pacientes_ids.append(ids["paciente_id"])
        creadas.append({"nombre": nombre, "correo": correo, "clave": clave})
        for _ in range(rng.choice([0, 1, 1, 2, 2, 3])):
            futura = rng.random() < 0.3
            dia = (ahora + timedelta(days=rng.randint(1, 14) if futura else -rng.randint(1, 90))).date()
            inicio = _slots(rng, dia)
            if not inicio or inicio in usados:
                continue
            usados.add(inicio)
            s = rng.choice(servs)
            fin = (datetime.strptime(inicio, fmt) + timedelta(minutes=s["duracion_min"])).strftime(fmt)
            if futura:
                estado, asist = ("confirmada", None) if (rng.random() < 0.6 or ver_pendientes >= 3) else ("pendiente", None)
            else:
                estado, asist = rng.choices([("atendida", "asistio"), ("cancelada", None), ("confirmada", "no_asistio")], [70, 20, 10])[0]
            cur = conn.execute(
                """INSERT INTO citas(paciente_id, servicio_id, inicio, fin, estado, canal, creado_en, actualizado_en, precio_centimos, deposito_pct, asistencia)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (ids["paciente_id"], s["id"], inicio, fin, estado, rng.choice(["web", "asistente", "web"]),
                 (datetime.strptime(inicio, fmt) - timedelta(days=rng.randint(1, 6))).strftime(fmt), ahora.strftime(fmt), s["precio_centimos"], 30, asist))
            cita = {"id": cur.lastrowid, "paciente_id": ids["paciente_id"]}
            pagada = s["precio_centimos"] > 0 and (estado in ("atendida", "confirmada"))
            if pagada:
                completo = rng.random() < 0.4
                monto = s["precio_centimos"] if completo else max(1, round(s["precio_centimos"] * 0.3))
                pagos._insertar(conn, cita, "pago_completo" if completo else "adelanto", rng.choice(["yape", "yape", "transferencia"]), monto, "aprobado",
                                str(rng.randint(10_000_000, 99_999_999)), "Verificado por la obstetra", "", datetime.strptime(inicio, fmt) - timedelta(days=1))
            elif futura and estado == "pendiente" and s["precio_centimos"] > 0 and ver_pendientes < 3:
                ver_pendientes += 1
                pagos._insertar(conn, cita, "adelanto", rng.choice(["yape", "transferencia"]), max(1, round(s["precio_centimos"] * 0.3)), "por_verificar",
                                str(rng.randint(10_000_000, 99_999_999)), "Código de operación informado por la paciente", "", ahora - timedelta(hours=rng.randint(1, 8)))
                conn.execute("UPDATE citas SET retencion_hasta=? WHERE id=?",
                             (min(ahora + timedelta(hours=20), datetime.strptime(inicio, fmt)).strftime(fmt), cita["id"]))
    # consultas anonimizadas a miraIA (sin texto ni datos de las pacientes)
    nombres_i, pesos = zip(*INTENCIONES_PESO)
    for _ in range(320):
        decision = rng.choices(["regla", "ml", "flujo", "no_entendido", "derivacion", "alarma"], [70, 12, 12, 3, 2, 1])[0]
        i = rng.choices(nombres_i, pesos)[0]
        conn.execute(
            """INSERT INTO consultas_asistente(fecha, sesion_anonima, intencion_regla, intencion_ml, confianza_ml, decision, alarma, derivada, longitud)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            ((ahora - timedelta(days=rng.randint(0, 60), minutes=rng.randint(0, 1400))).strftime(fmt), secrets.token_hex(6),
             i if decision in ("regla", "flujo") else None, i if rng.random() < 0.7 else None, round(rng.uniform(0.45, 0.97), 2),
             decision, int(decision == "alarma"), int(decision in ("alarma", "derivacion")), rng.randint(8, 90)))
    for k, (tipo, msg, terminos) in enumerate(ALERTAS):
        revisada = k % 3 == 0
        conn.execute("INSERT INTO alertas(tipo, paciente_id, mensaje_anonimizado, terminos, estado, creado_en, revisado_en, nota_revision) VALUES (?,?,?,?,?,?,?,?)",
                     (tipo, rng.choice(pacientes_ids), msg, terminos, "revisada" if revisada else "pendiente",
                      (ahora - timedelta(days=rng.randint(0, 20))).strftime(fmt), ahora.strftime(fmt) if revisada else None, "Se contactó a la paciente" if revisada else ""))
    actividad.registrar(conn, admin["id"], "ejemplos_cargados", f"pacientes={len(creadas)}", ahora)
    return creadas


def main() -> None:
    import csv

    from database import db

    conn = db.conectar()
    db.inicializar(conn)
    fila = conn.execute("SELECT * FROM usuarios WHERE rol='administrador' ORDER BY id LIMIT 1").fetchone()
    if not fila:
        print("Primero crea la administradora: python -m database.crear_admin")
        return
    admin = {"id": fila["id"], "rol": "administrador", "nombre": fila["nombre"], "paciente_id": None}
    try:
        creadas = cargar_ejemplos(conn, admin)
    except ErrorValidacion as exc:
        print(exc)
        return
    with open("credenciales_ejemplo.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["nombre", "correo", "clave"])
        w.writeheader()
        w.writerows(creadas)
    print(f"Se cargaron {len(creadas)} pacientes de ejemplo. Credenciales en credenciales_ejemplo.csv (no lo subas a GitHub).")


if __name__ == "__main__":
    main()
