"""Pruebas de pagos: Yape y transferencia con verificación manual de la obstetra, reembolsos, retención de horario y seguridad."""
import itertools
import re
import sqlite3
import unittest
from datetime import datetime, timedelta
from unittest import mock

from database import db
from modules import agenda, citas, pagos, pasarela, riesgo
from modules.permisos import AccesoDenegado
from modules.seguridad import ErrorValidacion
from tests.base import AHORA, BaseDB


class TestProteccionDeTarjetas(unittest.TestCase):
    def test_luhn_y_marcas(self):
        self.assertTrue(pasarela.luhn_valido("4111 1111 1111 1111"))
        self.assertFalse(pasarela.luhn_valido("4111 1111 1111 1112"))
        self.assertEqual(pasarela.marca_tarjeta("4111111111111111"), "Visa")

    def test_detecta_y_oculta_tarjetas_en_texto(self):
        self.assertTrue(pasarela.parece_numero_de_tarjeta("mi tarjeta es 4111 1111 1111 1111 gracias"))
        self.assertFalse(pasarela.parece_numero_de_tarjeta("mi celular es 987654321"))
        self.assertNotIn("4111", pasarela.ocultar_tarjetas("paga con 4111 1111 1111 1111 por favor"))
        self.assertIn("[tarjeta oculta]", pasarela.ocultar_tarjetas("paga con 4111 1111 1111 1111 por favor"))


class BasePagos(BaseDB):
    _n = itertools.count(1)

    def setUp(self):
        super().setUp()
        self.dia = self.proximo_dia_habil(5)  # con más de 24 h de anticipación
        self.inicio = f"{self.dia} 10:00"

    def reservar(self, actor=None, con_retencion=True, inicio=None):
        actor = actor or self.ana
        return citas.reservar(self.conn, actor, actor["paciente_id"], self.serv, inicio or self.inicio, canal="web", ahora=AHORA,
                              con_retencion=con_retencion)

    def informar(self, cid, modalidad="adelanto", metodo="yape", actor=None, ahora=AHORA, codigo=None):
        return pagos.reportar_pago(self.conn, actor or self.ana, cid, modalidad, metodo, codigo or f"OP{next(self._n):08d}", ahora)

    def estado_cita(self, cid):
        return self.conn.execute("SELECT estado FROM citas WHERE id=?", (cid,)).fetchone()[0]

    def pagar(self, cid, modalidad="adelanto", metodo="yape", actor=None, ahora=AHORA):
        """Camino completo: la paciente informa el pago y la obstetra lo aprueba."""
        r = self.informar(cid, modalidad, metodo, actor, ahora)
        v = pagos.verificar_pago(self.conn, self.admin, r["pago_id"], True, "", ahora)
        return {**r, "aprobado": True, "cita_estado": self.estado_cita(cid), "saldo": v["saldo"]}


class TestInformarYVerificar(BasePagos):
    def test_la_cita_copia_el_precio_del_servicio(self):
        cid = self.reservar()
        precio = self.conn.execute("SELECT precio_centimos FROM servicios WHERE id=?", (self.serv,)).fetchone()[0]
        self.assertGreater(precio, 0)
        self.assertEqual(pagos.totales(self.conn, cid)["total"], precio)

    def test_informar_deja_el_pago_por_verificar_y_no_confirma(self):
        cid = self.reservar()
        r = self.informar(cid)
        self.assertEqual(r["estado"], "por_verificar")
        self.assertEqual(self.estado_cita(cid), "pendiente")
        self.assertEqual(pagos.totales(self.conn, cid)["pagado"], 0)  # solo cuenta lo verificado
        op = pagos.opciones(self.conn, self.ana, cid)
        self.assertTrue(op["en_verificacion"])
        self.assertEqual(op["modalidades"], {})

    def test_no_se_puede_informar_otro_pago_mientras_se_verifica(self):
        cid = self.reservar()
        self.informar(cid)
        with self.assertRaises(ErrorValidacion):
            self.informar(cid, "completo", "transferencia")

    def test_aprobar_confirma_la_cita_y_deja_saldo(self):
        with mock.patch.object(riesgo, "probabilidad", return_value=0.05):
            cid = self.reservar()
        op = pagos.opciones(self.conn, self.ana, cid)
        total = op["total"]
        self.assertEqual(op["modalidades"]["adelanto"], round(total * 0.30))
        r = self.pagar(cid, "adelanto")
        self.assertEqual(r["cita_estado"], "confirmada")
        self.assertEqual(r["saldo"], total - round(total * 0.30))
        self.assertEqual(pagos.estado_pago(pagos.totales(self.conn, cid)), "adelanto")
        self.assertIsNone(self.conn.execute("SELECT retencion_hasta FROM citas WHERE id=?", (cid,)).fetchone()[0])

    def test_rechazar_no_confirma_y_permite_reintentar(self):
        cid = self.reservar()
        r = self.informar(cid)
        pagos.verificar_pago(self.conn, self.admin, r["pago_id"], False, "No aparece el pago", AHORA)
        fila = self.conn.execute("SELECT estado, motivo_rechazo FROM pagos WHERE id=?", (r["pago_id"],)).fetchone()
        self.assertEqual((fila["estado"], fila["motivo_rechazo"]), ("rechazado", "No aparece el pago"))
        self.assertEqual(self.estado_cita(cid), "pendiente")
        self.assertFalse(pagos.opciones(self.conn, self.ana, cid)["en_verificacion"])
        self.assertEqual(self.informar(cid)["estado"], "por_verificar")  # puede corregir e informar de nuevo

    def test_un_pago_ya_revisado_no_se_revisa_dos_veces(self):
        cid = self.reservar()
        r = self.informar(cid)
        pagos.verificar_pago(self.conn, self.admin, r["pago_id"], True, "", AHORA)
        with self.assertRaises(ErrorValidacion):
            pagos.verificar_pago(self.conn, self.admin, r["pago_id"], False, "", AHORA)

    def test_el_codigo_de_operacion_no_se_repite(self):
        c1 = self.reservar()
        c2 = self.reservar(actor=self.bea, inicio=f"{self.dia} 11:00")
        p1 = self.informar(c1, codigo="12345678")
        with self.assertRaises(ErrorValidacion):
            self.informar(c2, actor=self.bea, codigo="12 34 56 78")  # mismo código, escrito con espacios
        pagos.verificar_pago(self.conn, self.admin, p1["pago_id"], False, "Código de otro pago", AHORA)
        self.assertEqual(self.informar(c2, actor=self.bea, codigo="12345678")["estado"], "por_verificar")  # ya rechazado: se libera el código

    def test_codigos_y_metodos_invalidos(self):
        cid = self.reservar()
        for malo in ("", "123", "ab#cd1234", "x" * 31, None):
            with self.assertRaises(ErrorValidacion, msg=repr(malo)):
                pagos.reportar_pago(self.conn, self.ana, cid, "adelanto", "yape", malo, AHORA)
        for metodo in ("tarjeta_credito", "tarjeta_debito", "bitcoin", "efectivo_consultorio"):
            with self.assertRaises(ErrorValidacion, msg=metodo):
                pagos.reportar_pago(self.conn, self.ana, cid, "adelanto", metodo, "12345678", AHORA)
        with self.assertRaises(ErrorValidacion):
            pagos.reportar_pago(self.conn, self.ana, cid, "gratis", "yape", "12345678", AHORA)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM pagos").fetchone()[0], 0)

    def test_el_monto_lo_decide_el_servidor(self):
        cid = self.reservar()
        esperado = pagos.opciones(self.conn, self.ana, cid)["modalidades"]["adelanto"]
        self.assertEqual(self.informar(cid)["monto"], esperado)

    def test_adelanto_y_luego_saldo_por_transferencia(self):
        cid = self.reservar()
        self.pagar(cid, "adelanto", "yape")
        self.assertEqual(list(pagos.opciones(self.conn, self.ana, cid)["modalidades"]), ["saldo"])
        r = self.pagar(cid, "saldo", "transferencia")
        self.assertEqual(r["saldo"], 0)
        self.assertEqual(pagos.estado_pago(pagos.totales(self.conn, cid)), "pagado")
        self.assertEqual(pagos.opciones(self.conn, self.ana, cid)["modalidades"], {})

    def test_pago_completo(self):
        cid = self.reservar()
        r = self.pagar(cid, "completo", "yape")
        self.assertEqual((r["concepto"], r["saldo"], r["cita_estado"]), ("pago_completo", 0, "confirmada"))

    def test_no_se_puede_pagar_dos_veces_el_adelanto_ni_el_saldo_sin_adelanto(self):
        cid = self.reservar()
        with self.assertRaises(ErrorValidacion):
            self.informar(cid, "saldo")
        self.pagar(cid, "adelanto")
        for mod in ("adelanto", "completo"):
            with self.assertRaises(ErrorValidacion):
                self.informar(cid, mod)

    def test_tras_demasiados_rechazos_se_bloquea_el_aviso(self):
        cid = self.reservar()
        for _ in range(pagos.MAX_RECHAZOS_30_MIN):
            r = self.informar(cid)
            pagos.verificar_pago(self.conn, self.admin, r["pago_id"], False, "", AHORA)
        with self.assertRaises(ErrorValidacion):
            self.informar(cid)

    def test_permisos(self):
        cid = self.reservar()
        with self.assertRaises(AccesoDenegado):
            self.informar(cid, actor=self.bea)
        with self.assertRaises(AccesoDenegado):
            pagos.opciones(self.conn, self.bea, cid)
        r = self.informar(cid)
        with self.assertRaises(AccesoDenegado):
            pagos.verificar_pago(self.conn, self.ana, r["pago_id"], True, "", AHORA)  # la paciente no se aprueba a sí misma
        with self.assertRaises(AccesoDenegado):
            pagos.pendientes_de_verificar(self.conn, self.ana)
        with self.assertRaises(AccesoDenegado):
            pagos.registrar_en_consultorio(self.conn, self.ana, cid, 1000)
        with self.assertRaises(AccesoDenegado):
            pagos.indicadores(self.conn, self.ana, AHORA.date(), AHORA.date())
        with self.assertRaises(AccesoDenegado):
            pagos.comprobante_texto(self.conn, self.bea, r["pago_id"])
        self.assertIn("MIR-", pagos.comprobante_texto(self.conn, self.ana, r["pago_id"]))

    def test_la_bandeja_de_la_obstetra_lista_lo_pendiente(self):
        cid = self.reservar()
        self.informar(cid, codigo="55667788")
        lista = pagos.pendientes_de_verificar(self.conn, self.admin)
        self.assertEqual([(g["paciente"], g["referencia"], g["cita_estado"]) for g in lista], [("Ana Prueba", "55667788", "pendiente")])

    def test_no_se_aprueba_el_pago_de_una_cita_cancelada(self):
        cid = self.reservar()
        r = self.informar(cid)
        citas.cancelar(self.conn, self.ana, cid, AHORA)
        with self.assertRaises(ErrorValidacion):
            pagos.verificar_pago(self.conn, self.admin, r["pago_id"], True, "", AHORA)
        pagos.verificar_pago(self.conn, self.admin, r["pago_id"], False, "Cita cancelada: devolver", AHORA)  # sí se puede rechazar

    def test_no_se_guardan_datos_de_tarjeta(self):
        cid = self.reservar()
        self.pagar(cid, "adelanto")
        fabrica, self.conn.row_factory = self.conn.row_factory, None
        try:
            volcado = "\n".join(self.conn.iterdump())
        finally:
            self.conn.row_factory = fabrica
        self.assertNotRegex(volcado, r"\b4\d{3}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}\b")

    def test_la_obstetra_registra_pago_en_el_consultorio(self):
        cid = self.reservar()
        self.pagar(cid, "adelanto")
        saldo = pagos.totales(self.conn, cid)["saldo"]
        with self.assertRaises(ErrorValidacion):
            pagos.registrar_en_consultorio(self.conn, self.admin, cid, saldo + 1)
        self.assertEqual(pagos.registrar_en_consultorio(self.conn, self.admin, cid, saldo, ahora=AHORA)["saldo"], 0)

    def test_comprobante_sin_leyendas_de_demostracion(self):
        cid = self.reservar()
        r = self.informar(cid)
        texto = pagos.comprobante_texto(self.conn, self.ana, r["pago_id"])
        self.assertIn("En verificación", texto)
        pagos.verificar_pago(self.conn, self.admin, r["pago_id"], True, "", AHORA)
        texto = pagos.comprobante_texto(self.conn, self.ana, r["pago_id"])
        self.assertIn("Verificado", texto)
        self.assertNotRegex(texto.lower(), r"demostraci|simulad")
        self.assertIn("no reemplaza la boleta", texto.lower())


class TestRetencionYReembolso(BasePagos):
    def test_horario_retenido_se_libera_si_no_se_paga(self):
        cid = self.reservar()
        self.assertNotIn("10:00", agenda.horarios_libres(self.conn, self.dia, ahora=AHORA))
        tarde = AHORA + timedelta(minutes=16)
        self.assertIn("10:00", agenda.horarios_libres(self.conn, self.dia, ahora=tarde))
        self.assertEqual(self.estado_cita(cid), "cancelada")
        with self.assertRaises(ErrorValidacion):
            self.informar(cid, ahora=tarde)

    def test_el_pago_informado_mantiene_el_horario_mientras_se_verifica(self):
        cid = self.reservar()
        self.informar(cid, ahora=AHORA + timedelta(minutes=5))
        agenda.horarios_libres(self.conn, self.dia, ahora=AHORA + timedelta(hours=5))
        self.assertEqual(self.estado_cita(cid), "pendiente")  # sigue reservada: la obstetra aún no revisa
        agenda.horarios_libres(self.conn, self.dia, ahora=AHORA + timedelta(hours=25))
        self.assertEqual(self.estado_cita(cid), "cancelada")  # pasó el plazo de verificación

    def test_el_pago_aprobado_a_tiempo_evita_que_se_libere(self):
        cid = self.reservar()
        self.pagar(cid, "adelanto", ahora=AHORA + timedelta(minutes=5))
        agenda.horarios_libres(self.conn, self.dia, ahora=AHORA + timedelta(hours=30))
        self.assertEqual(self.estado_cita(cid), "confirmada")

    def test_un_pago_rechazado_da_un_plazo_corto_para_corregir(self):
        cid = self.reservar()
        r = self.informar(cid)
        pagos.verificar_pago(self.conn, self.admin, r["pago_id"], False, "", AHORA + timedelta(minutes=30))
        agenda.horarios_libres(self.conn, self.dia, ahora=AHORA + timedelta(hours=1))
        self.assertEqual(self.estado_cita(cid), "pendiente")
        agenda.horarios_libres(self.conn, self.dia, ahora=AHORA + timedelta(hours=4))
        self.assertEqual(self.estado_cita(cid), "cancelada")

    def test_reembolso_total_si_cancela_con_24_horas_o_mas(self):
        cid = self.reservar()
        self.pagar(cid, "completo")
        total = pagos.totales(self.conn, cid)["total"]
        d = citas.cancelar(self.conn, self.ana, cid, AHORA)
        self.assertEqual((d["reembolsado"], d["retenido"]), (total, 0))
        self.assertEqual(pagos.estado_pago(pagos.totales(self.conn, cid)), "reembolsado")
        detalle = self.conn.execute("SELECT detalle FROM pagos WHERE concepto='reembolso'").fetchone()[0]
        self.assertIn("manual", detalle.lower())  # la devolución del dinero la hace la obstetra

    def test_adelanto_retenido_si_cancela_con_menos_de_24_horas(self):
        cid = self.reservar()
        self.pagar(cid, "adelanto")
        adelanto = pagos.totales(self.conn, cid)["neto"]
        d = citas.cancelar(self.conn, self.ana, cid, datetime.strptime(self.inicio + ":00", "%Y-%m-%d %H:%M:%S") - timedelta(hours=3))
        self.assertEqual((d["reembolsado"], d["retenido"]), (0, adelanto))

    def test_si_cancela_el_consultorio_siempre_hay_reembolso_total(self):
        cid = self.reservar()
        self.pagar(cid, "adelanto")
        adelanto = pagos.totales(self.conn, cid)["neto"]
        d = citas.cancelar(self.conn, self.admin, cid, datetime.strptime(self.inicio + ":00", "%Y-%m-%d %H:%M:%S") - timedelta(hours=1))
        self.assertEqual(d["reembolsado"], adelanto)

    def test_reprogramar_mantiene_el_pago_y_la_confirmacion(self):
        cid = self.reservar()
        self.pagar(cid, "adelanto")
        citas.reprogramar(self.conn, self.ana, cid, f"{self.dia} 11:30", AHORA)
        self.assertEqual(self.estado_cita(cid), "confirmada")
        self.assertGreater(pagos.totales(self.conn, cid)["neto"], 0)

    def test_pagar_en_consultorio_solo_con_riesgo_bajo(self):
        with mock.patch.object(riesgo, "probabilidad", return_value=0.60):
            cid = self.reservar()
        op = pagos.opciones(self.conn, self.ana, cid)
        self.assertEqual((op["deposito_pct"], op["en_consultorio"], op["obligatorio"]), (50, False, True))
        with self.assertRaises(ErrorValidacion):
            pagos.elegir_pago_en_consultorio(self.conn, self.ana, cid, AHORA)
        with mock.patch.object(riesgo, "probabilidad", return_value=0.05):
            cid2 = self.reservar(inicio=f"{self.dia} 12:00")
        self.assertTrue(pagos.opciones(self.conn, self.ana, cid2)["en_consultorio"])
        pagos.elegir_pago_en_consultorio(self.conn, self.ana, cid2, AHORA)
        agenda.horarios_libres(self.conn, self.dia, ahora=AHORA + timedelta(hours=1))
        self.assertEqual(self.estado_cita(cid2), "pendiente")


class TestInasistenciaEIndicadores(BasePagos):
    def test_no_asistio_retiene_el_adelanto_y_sube_el_riesgo_futuro(self):
        cid = self.reservar()
        self.pagar(cid, "adelanto")
        adelanto = pagos.totales(self.conn, cid)["neto"]
        despues = datetime.strptime(self.inicio + ":00", "%Y-%m-%d %H:%M:%S") + timedelta(hours=1)
        with self.assertRaises(ErrorValidacion):
            citas.marcar_no_asistio(self.conn, self.admin, cid, AHORA)
        self.assertEqual(citas.marcar_no_asistio(self.conn, self.admin, cid, despues)["retenido"], adelanto)
        f = riesgo.extraer_features(self.conn, self.ana["paciente_id"], datetime.strptime(f"{self.dia} 15:00:00", "%Y-%m-%d %H:%M:%S"), ahora=AHORA)
        self.assertEqual(f["inasistencias_previas"], 1)
        with self.assertRaises(AccesoDenegado):
            citas.marcar_no_asistio(self.conn, self.ana, cid, despues)

    def test_indicadores_de_ingresos(self):
        a = self.reservar()
        self.pagar(a, "completo", "yape")
        b = self.reservar(inicio=f"{self.dia} 11:00")
        self.pagar(b, "adelanto", "transferencia")
        c = self.reservar(inicio=f"{self.dia} 12:00")
        r = self.informar(c)
        pagos.verificar_pago(self.conn, self.admin, r["pago_id"], False, "", AHORA)
        d = self.reservar(inicio=f"{self.dia} 15:00")
        self.informar(d)  # queda por verificar
        citas.cancelar(self.conn, self.ana, b, AHORA)
        ind = pagos.indicadores(self.conn, self.admin, AHORA.date(), AHORA.date(), AHORA)
        self.assertEqual((ind["pagos_aprobados"], ind["pagos_rechazados"], ind["pagos_por_verificar"]), (2, 1, 1))
        self.assertGreater(ind["reembolsado"], 0)
        self.assertEqual(ind["neto"], ind["cobrado"] - ind["reembolsado"])
        self.assertEqual(set(ind["por_metodo"]), {"yape", "transferencia"})


class TestMigracion(unittest.TestCase):
    def test_base_anterior_a_los_pagos_se_migra_sin_perder_datos(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript("""
            CREATE TABLE servicios (id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL UNIQUE, descripcion TEXT NOT NULL,
                duracion_min INTEGER NOT NULL, preparacion TEXT NOT NULL DEFAULT '', palabras_clave TEXT NOT NULL DEFAULT '',
                activo INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE citas (id INTEGER PRIMARY KEY AUTOINCREMENT, paciente_id INTEGER NOT NULL, servicio_id INTEGER NOT NULL,
                inicio TEXT NOT NULL, fin TEXT NOT NULL, estado TEXT NOT NULL, motivo TEXT NOT NULL DEFAULT '', canal TEXT NOT NULL DEFAULT 'web',
                nota_admin TEXT NOT NULL DEFAULT '', reprogramaciones INTEGER NOT NULL DEFAULT 0, creado_en TEXT NOT NULL, actualizado_en TEXT NOT NULL);
            INSERT INTO servicios(nombre, descripcion, duracion_min) VALUES ('Atención del embarazo (control prenatal)', 'x', 30);
            INSERT INTO citas(paciente_id, servicio_id, inicio, fin, estado, creado_en, actualizado_en)
                VALUES (1, 1, '2026-12-10 10:00:00', '2026-12-10 10:30:00', 'pendiente', 'a', 'a');
        """)
        db.inicializar(conn)
        db.inicializar(conn)  # idempotente
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(citas)")}
        self.assertTrue({"precio_centimos", "deposito_pct", "riesgo_inasistencia", "retencion_hasta", "asistencia"} <= cols)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM citas").fetchone()[0], 1)
        self.assertEqual(conn.execute("SELECT precio_centimos FROM servicios WHERE id=1").fetchone()[0], 8000)
        self.assertIsNotNone(conn.execute("SELECT 1 FROM reglas_intencion WHERE intencion='pagar_cita'").fetchone())


if __name__ == "__main__":
    unittest.main()


class TestMigracionDePagos(unittest.TestCase):
    def test_tabla_de_pagos_anterior_se_recrea_sin_perder_filas(self):
        antiguo = db.SCHEMA_PATH.read_text(encoding="utf-8").replace("'aprobado', 'rechazado', 'por_verificar'", "'aprobado', 'rechazado'").replace("'yape', 'transferencia',", "'yape',")
        antiguo = re.sub(r"CREATE UNIQUE INDEX IF NOT EXISTS ux_pagos_operacion.*?;", "", antiguo, flags=re.S)
        conn = db.conectar(":memory:")
        conn.executescript(antiguo)
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("INSERT INTO pagos(cita_id, paciente_id, concepto, metodo, monto_centimos, estado, referencia, comprobante, creado_en) "
                     "VALUES (1, 1, 'adelanto', 'tarjeta_credito', 2400, 'aprobado', 'X1', 'MIR-OLD-1', '2026-01-01 10:00:00')")
        db.inicializar(conn)
        db.inicializar(conn)  # idempotente
        self.assertIn("por_verificar", conn.execute("SELECT sql FROM sqlite_master WHERE name='pagos'").fetchone()["sql"])
        fila = conn.execute("SELECT metodo, monto_centimos, comprobante FROM pagos").fetchone()
        self.assertEqual((fila["metodo"], fila["monto_centimos"], fila["comprobante"]), ("tarjeta_credito", 2400, "MIR-OLD-1"))
        self.assertIsNotNone(conn.execute("SELECT 1 FROM sqlite_master WHERE name='ux_pagos_operacion'").fetchone())
        conn.close()
