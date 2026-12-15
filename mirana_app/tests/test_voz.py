"""Pruebas de la voz de miraIA (sin red: los servicios externos se reemplazan por dobles)."""
import io
import struct
import unittest
import wave
from unittest.mock import patch

from modules import voz


def _wav(segundos: float, tasa: int = 16000) -> bytes:
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(tasa)
        w.writeframes(struct.pack("<h", 0) * int(tasa * segundos))
    return b.getvalue()


class TestValidarAudio(unittest.TestCase):
    def test_audio_valido(self):
        self.assertIsNone(voz.validar_audio(_wav(2)))

    def test_vacio_corrupto_corto_y_largo(self):
        self.assertIn("No recibí", voz.validar_audio(b""))
        self.assertIn("No pude leer", voz.validar_audio(b"esto no es un wav"))
        self.assertIn("muy corto", voz.validar_audio(_wav(0.1)))
        self.assertIn("más de", voz.validar_audio(_wav(61)))

    def test_demasiado_grande(self):
        with patch.object(voz.settings, "VOZ_MAX_BYTES_AUDIO", 1000):
            self.assertIn("demasiado grande", voz.validar_audio(_wav(2)))


class TestTranscribir(unittest.TestCase):
    def test_rechaza_audio_invalido_sin_llamar_a_servicios(self):
        r = voz.transcribir(b"basura")
        self.assertFalse(r.ok)
        self.assertTrue(r.error)

    def test_texto_reconocido(self):
        import speech_recognition as sr
        with patch.object(sr.Recognizer, "recognize_google", return_value="  quiero reservar una cita  "):
            r = voz.transcribir(_wav(2))
        self.assertTrue(r.ok)
        self.assertEqual(r.texto, "quiero reservar una cita")

    def test_no_se_entendio_y_servicio_caido(self):
        import speech_recognition as sr
        with patch.object(sr.Recognizer, "recognize_google", side_effect=sr.UnknownValueError()):
            self.assertIn("entender", voz.transcribir(_wav(2)).error)
        with patch.object(sr.Recognizer, "recognize_google", side_effect=sr.RequestError("sin red")):
            self.assertIn("no respondió", voz.transcribir(_wav(2)).error)

    def test_error_inesperado_no_filtra_detalles(self):
        import speech_recognition as sr
        with patch.object(sr.Recognizer, "recognize_google", side_effect=RuntimeError("detalle interno secreto")):
            r = voz.transcribir(_wav(2))
        self.assertFalse(r.ok)
        self.assertNotIn("secreto", r.error)


class TestTextoParaVoz(unittest.TestCase):
    def test_quita_formato_y_emojis(self):
        t = voz.texto_para_voz("💳 **Precios**\n\n- Estimulación prenatal: **S/ 60.00**")
        self.assertNotIn("*", t)
        self.assertNotIn("💳", t)
        self.assertNotIn("- ", t)
        self.assertIn("60 soles", t)

    def test_montos_porcentajes_fechas_y_horas(self):
        self.assertIn("80 soles con 50 céntimos", voz.texto_para_voz("Cuesta S/ 80.50"))
        self.assertIn("30 por ciento", voz.texto_para_voz("adelanto de 30 %"))
        self.assertIn("1 de diciembre de 2026", voz.texto_para_voz("martes 01/12/2026 a las 14:00"))
        self.assertIn("09:00 a 13:00", voz.texto_para_voz("Lunes: 09:00–13:00"))

    def test_enlaces_y_numeros_largos(self):
        t = voz.texto_para_voz("Mira [aquí](https://ejemplo.com/x) o https://otro.com")
        self.assertNotIn("http", t)
        self.assertIn("aquí", t)
        self.assertIn("9 5 1 9 5 0 0 0 2 5 8 8", voz.texto_para_voz("WhatsApp 951950002588"))

    def test_recorta_en_final_de_oracion(self):
        largo = "Esta es una oración de prueba. " * 60
        t = voz.texto_para_voz(largo, max_caracteres=200)
        self.assertLessEqual(len(t), 200 + len(" El resto lo puedes leer en pantalla."))
        self.assertTrue(t.endswith("pantalla."))
        self.assertIn("oración de prueba.", t)

    def test_vacio(self):
        self.assertEqual(voz.texto_para_voz(""), "")
        self.assertEqual(voz.texto_para_voz("🙂🙂"), "")


class TestSintetizar(unittest.TestCase):
    def test_usa_edge_tts(self):
        with patch.object(voz, "_ejecutar", return_value=b"MP3"), patch.object(voz, "_edge_tts", new=lambda *a: None):
            self.assertEqual(voz.sintetizar("Hola, soy miraIA."), b"MP3")

    def test_respaldo_gtts_si_falla_edge(self):
        with patch.object(voz, "_ejecutar", side_effect=RuntimeError("sin red")), \
                patch.object(voz, "_edge_tts", new=lambda *a: None), patch.object(voz, "_gtts", return_value=b"GTTS"):
            self.assertEqual(voz.sintetizar("Hola"), b"GTTS")

    def test_devuelve_none_si_todo_falla_o_no_hay_texto(self):
        with patch.object(voz, "_ejecutar", side_effect=RuntimeError("x")), patch.object(voz, "_edge_tts", new=lambda *a: None), \
                patch.object(voz, "_gtts", side_effect=RuntimeError("x")):
            self.assertIsNone(voz.sintetizar("Hola"))
        self.assertIsNone(voz.sintetizar("🙂"))

    def test_voz_configurable_por_secreto(self):
        visto = {}

        def falso(texto, v):
            visto["voz"] = v
        with patch.object(voz, "_edge_tts", new=falso), patch.object(voz, "_ejecutar", return_value=b"MP3"), \
                patch.object(voz.settings, "obtener_secreto", return_value="es-PE-AlexNeural"):
            voz.sintetizar("Hola")
        self.assertEqual(visto.get("voz"), "es-PE-AlexNeural")


if __name__ == "__main__":
    unittest.main()
