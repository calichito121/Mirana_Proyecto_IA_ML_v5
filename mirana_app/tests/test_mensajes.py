"""Pruebas del chat directo paciente <-> obstetra: permisos, validaciones, lectura, límites y alarmas."""
import unittest
from datetime import timedelta

from database import db
from modules import alertas, auth, mensajes, pacientes
from modules.permisos import AccesoDenegado
from modules.seguridad import ErrorValidacion
from tests.base import AHORA, CLAVE_PAC, BaseDB


class TestMensajes(BaseDB):
    def setUp(self):
        super().setUp()
        self.pa, self.pb = self.ana["paciente_id"], self.bea["paciente_id"]

    # ---------------------------------------------------------------- envío y emisor
    def test_paciente_escribe_y_obstetra_responde(self):
        mensajes.enviar(self.conn, self.ana, self.pa, "Hola, ¿puedo adelantar mi cita?", AHORA)
        mensajes.enviar(self.conn, self.admin, self.pa, "Sí, te espero a las 9.", AHORA + timedelta(minutes=5))
        hilo = mensajes.listar(self.conn, self.ana, self.pa)
        self.assertEqual([m["emisor"] for m in hilo], ["paciente", "obstetra"])
        self.assertEqual(hilo[0]["texto"], "Hola, ¿puedo adelantar mi cita?")

    def test_el_emisor_lo_decide_el_rol_no_quien_llama(self):
        mensajes.enviar(self.conn, self.ana, self.pa, "Soy la paciente", AHORA)
        mensajes.enviar(self.conn, self.admin, self.pa, "Soy la obstetra", AHORA)
        self.assertEqual([m["emisor"] for m in mensajes.listar(self.conn, self.admin, self.pa)], ["paciente", "obstetra"])

    # ---------------------------------------------------------------- aislamiento entre pacientes
    def test_paciente_no_accede_a_la_conversacion_de_otra(self):
        mensajes.enviar(self.conn, self.ana, self.pa, "Mensaje privado de Ana", AHORA)
        for f in (lambda: mensajes.listar(self.conn, self.bea, self.pa),
                  lambda: mensajes.enviar(self.conn, self.bea, self.pa, "intrusa", AHORA),
                  lambda: mensajes.marcar_leidos(self.conn, self.bea, self.pa, AHORA)):
            with self.assertRaises(AccesoDenegado):
                f()
        self.assertEqual(len(mensajes.listar(self.conn, self.admin, self.pa)), 1)

    def test_paciente_no_usa_funciones_de_la_obstetra_y_sin_sesion_no_hay_acceso(self):
        with self.assertRaises(AccesoDenegado):
            mensajes.conversaciones(self.conn, self.ana)
        with self.assertRaises(AccesoDenegado):
            mensajes.no_leidos_admin(self.conn, self.ana)
        for actor in (None, {}):
            with self.assertRaises(AccesoDenegado):
                mensajes.listar(self.conn, actor, self.pa)
            with self.assertRaises(AccesoDenegado):
                mensajes.enviar(self.conn, actor, self.pa, "hola", AHORA)

    # ---------------------------------------------------------------- leídos / no leídos
    def test_no_leidos_y_marcar_leidos_en_ambos_sentidos(self):
        mensajes.enviar(self.conn, self.ana, self.pa, "Uno", AHORA)
        mensajes.enviar(self.conn, self.ana, self.pa, "Dos", AHORA)
        mensajes.enviar(self.conn, self.bea, self.pb, "De Bea", AHORA)
        self.assertEqual(mensajes.no_leidos_admin(self.conn, self.admin), 3)
        self.assertEqual(mensajes.no_leidos_de_paciente(self.conn, self.ana), 0)
        self.assertEqual(mensajes.marcar_leidos(self.conn, self.ana, self.pa, AHORA), 0)  # la paciente no «lee» sus propios mensajes
        self.assertEqual(mensajes.marcar_leidos(self.conn, self.admin, self.pa, AHORA), 2)
        self.assertEqual(mensajes.no_leidos_admin(self.conn, self.admin), 1)
        mensajes.enviar(self.conn, self.admin, self.pa, "Respuesta", AHORA)
        self.assertEqual(mensajes.no_leidos_de_paciente(self.conn, self.ana), 1)
        self.assertEqual(mensajes.no_leidos_de_paciente(self.conn, self.bea), 0)
        self.assertEqual(mensajes.marcar_leidos(self.conn, self.ana, self.pa, AHORA), 1)
        self.assertEqual(mensajes.no_leidos_de_paciente(self.conn, self.ana), 0)
        self.assertIsNotNone(mensajes.listar(self.conn, self.admin, self.pa)[-1]["leido_en"])

    def test_listar_devuelve_los_ultimos_en_orden(self):
        for i in range(7):
            mensajes.enviar(self.conn, self.admin, self.pa, f"m{i}", AHORA + timedelta(minutes=i))
        self.assertEqual([m["texto"] for m in mensajes.listar(self.conn, self.ana, self.pa, limite=3)], ["m4", "m5", "m6"])

    # ---------------------------------------------------------------- validaciones
    def test_mensajes_invalidos(self):
        for texto in ("", "   ", None, "\x00\x01"):
            with self.assertRaises(ErrorValidacion, msg=repr(texto)):
                mensajes.enviar(self.conn, self.ana, self.pa, texto, AHORA)
        with self.assertRaises(ErrorValidacion):
            mensajes.enviar(self.conn, self.ana, self.pa, "a" * 1001, AHORA)
        mensajes.enviar(self.conn, self.ana, self.pa, "a" * 1000, AHORA)

    def test_numero_de_tarjeta_se_oculta_antes_de_guardar(self):
        mensajes.enviar(self.conn, self.ana, self.pa, "Mi tarjeta es 4111 1111 1111 1111 gracias", AHORA)
        texto = mensajes.listar(self.conn, self.ana, self.pa)[0]["texto"]
        self.assertIn("[tarjeta oculta]", texto)
        self.assertNotIn("4111", texto)
        guardado = self.conn.execute("SELECT texto FROM mensajes_directos").fetchone()[0]
        self.assertNotIn("4111", guardado)

    def test_texto_malicioso_se_guarda_literal(self):
        raro = "'); DROP TABLE mensajes_directos;-- <script>alert(1)</script>"
        mensajes.enviar(self.conn, self.ana, self.pa, raro, AHORA)
        self.assertEqual(mensajes.listar(self.conn, self.admin, self.pa)[0]["texto"], raro)

    def test_paciente_inexistente_desactivada_o_sin_cuenta(self):
        with self.assertRaises(ErrorValidacion):
            mensajes.enviar(self.conn, self.admin, 99999, "hola", AHORA)
        sin_cuenta = pacientes.crear(self.conn, self.admin, "Carla Sin Cuenta", "955555555")
        with self.assertRaises(ErrorValidacion):
            mensajes.enviar(self.conn, self.admin, sin_cuenta, "hola", AHORA)
        pacientes.cambiar_estado(self.conn, self.admin, self.pb, False)
        with self.assertRaises(ErrorValidacion):
            mensajes.enviar(self.conn, self.admin, self.pb, "hola", AHORA)

    # ---------------------------------------------------------------- límite de envío
    def test_limite_de_mensajes_por_ventana(self):
        from config import settings
        for i in range(settings.MENSAJES_MAX_POR_VENTANA):
            mensajes.enviar(self.conn, self.ana, self.pa, f"mensaje {i}", AHORA)
        with self.assertRaises(ErrorValidacion):
            mensajes.enviar(self.conn, self.ana, self.pa, "uno más", AHORA)
        # otra paciente no se ve afectada, la obstetra tampoco, y pasada la ventana la paciente puede volver a escribir
        mensajes.enviar(self.conn, self.bea, self.pb, "hola", AHORA)
        mensajes.enviar(self.conn, self.admin, self.pa, "respuesta", AHORA)
        mensajes.enviar(self.conn, self.ana, self.pa, "ya pasó el tiempo", AHORA + timedelta(minutes=settings.MENSAJES_VENTANA_MIN + 1))

    # ---------------------------------------------------------------- signos de alarma
    def test_signo_de_alarma_crea_alerta(self):
        r = mensajes.enviar(self.conn, self.ana, self.pa, "tengo sangrado fuerte desde esta mañana", AHORA)
        self.assertTrue(r["alarma"])
        pendientes = alertas.listar(self.conn, self.admin, estado="pendiente", tipo="alarma")
        self.assertEqual(len(pendientes), 1)
        self.assertIn("Chat directo", pendientes[0]["mensaje"])

    def test_mensaje_normal_o_de_la_obstetra_no_crea_alerta(self):
        self.assertFalse(mensajes.enviar(self.conn, self.ana, self.pa, "¿a qué hora es mi cita?", AHORA)["alarma"])
        self.assertFalse(mensajes.enviar(self.conn, self.admin, self.pa, "si tienes sangrado fuerte ve a emergencia", AHORA)["alarma"])
        self.assertEqual(alertas.contar_pendientes(self.conn), 0)

    # ---------------------------------------------------------------- bandeja de la obstetra
    def test_bandeja_ordena_primero_las_que_tienen_mensajes_nuevos(self):
        mensajes.enviar(self.conn, self.bea, self.pb, "Hola obstetra", AHORA)
        filas = mensajes.conversaciones(self.conn, self.admin)
        self.assertEqual(filas[0]["paciente_id"], self.pb)
        self.assertEqual(filas[0]["sin_leer"], 1)
        self.assertEqual({f["paciente_id"] for f in filas}, {self.pa, self.pb})
        mensajes.marcar_leidos(self.conn, self.admin, self.pb, AHORA)
        self.assertEqual(mensajes.conversaciones(self.conn, self.admin)[0]["sin_leer"], 0)

    def test_bandeja_no_incluye_desactivadas_ni_sin_cuenta(self):
        pacientes.crear(self.conn, self.admin, "Carla Sin Cuenta", "955555555")
        pacientes.cambiar_estado(self.conn, self.admin, self.pb, False)
        self.assertEqual([f["paciente_id"] for f in mensajes.conversaciones(self.conn, self.admin)], [self.pa])

    # ---------------------------------------------------------------- persistencia y presentación
    def test_base_antigua_recibe_la_tabla_sin_perder_datos(self):
        self.conn.execute("DROP TABLE mensajes_directos")
        db.inicializar(self.conn)
        mensajes.enviar(self.conn, self.ana, self.pa, "funciona tras migrar", AHORA)
        self.assertEqual(len(mensajes.listar(self.conn, self.ana, self.pa)), 1)

    def test_eliminar_paciente_borra_su_conversacion(self):
        mensajes.enviar(self.conn, self.ana, self.pa, "hola", AHORA)
        self.conn.execute("DELETE FROM pacientes WHERE id=?", (self.pa,))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM mensajes_directos").fetchone()[0], 0)

    def test_texto_seguro_markdown_neutraliza_imagenes_y_enlaces_enganosos(self):
        t = mensajes.texto_seguro_markdown("![x](http://rastreo.com/p.png) [Paga aquí](http://mala.com) **negrita** # título\nlínea 2")
        self.assertNotIn("![", t.replace("\\!\\[", ""))
        self.assertIn("\\[Paga aquí\\]\\(", t)
        self.assertIn("\\*\\*negrita\\*\\*", t)
        self.assertIn("  \n", t)


if __name__ == "__main__":
    unittest.main()
