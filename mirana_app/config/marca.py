"""Datos de la marca, de la portada y de los medios de pago. Todo lo de aquí es texto editable.

Los datos sensibles (cuenta bancaria, dirección) se pueden sobrescribir con Secrets/variables de entorno sin tocar el código:
MIRANA_WHATSAPP, MIRANA_DIRECCION, MIRANA_CUENTA_BANCO, MIRANA_CUENTA_NUMERO, MIRANA_CUENTA_TITULAR, MIRANA_CUENTA_CCI.
"""
from config import settings

NOMBRE_MARCA = "Obstetra Erika Sandy Huanilo"
NOMBRE_CORTO = "Obstetra Sandy"
NOMBRE_IA = "miraIA"  # nombre de la asistente virtual
LEMA_IA = "Tu asistente de salud femenina: reserva, paga y resuelve tus dudas conversando"
RAZON_SOCIAL = "Mirana Consultores S.A.C."
UBICACION = "Carabayllo, Lima, Perú"
ETIQUETA = "Salud sexual, reproductiva y maternal"
TITULAR = "Atención obstétrica integral, cálida y personalizada"
SUBTITULO = ("Te acompaño en tu embarazo y en cada etapa de tu salud como mujer: métodos anticonceptivos, prevención, "
             "salud sexual e ITS. Un consultorio seguro, cercano y sin juicios.")
MISION = ("Brindar atención obstétrica integral, cálida y personalizada, acompañando a la mujer y a su familia en cada etapa de su salud sexual, "
          "reproductiva y maternal mediante prácticas seguras, prevención oportuna y un trato humano de excelencia.")
VISION = ("Ser un consultorio obstétrico referente en la comunidad por nuestra calidad asistencial, calidez humana y compromiso constante con el "
          "bienestar materno-infantil y el empoderamiento de la salud femenina.")
ESPECIALIDADES = ["Preparación para el parto", "Estimulación prenatal", "Prevención de cáncer", "Métodos anticonceptivos", "Orientación en salud sexual"]
SOBRE_MI = ("Soy obstetra y mi trabajo es acompañarte en tu embarazo y en todas tus etapas como mujer. Hablo claro y sin tecnicismos innecesarios, "
            "con calidez y sin tabúes, porque creo en la prevención, en la información y en que te sientas segura al preguntar.")
COMO_TRABAJO = [
    ("Consultorio seguro", "Atención cercana, empática y sin juicios. Aquí puedes preguntar lo que quieras."),
    ("Información clara", "Te explico sin tecnicismos innecesarios para que entiendas y decidas con confianza."),
    ("Prevención y acompañamiento", "Controles a tiempo y seguimiento real en cada etapa de tu vida."),
    ("Siempre a tu alcance", "miraIA, mi asistente con IA, te atiende las 24 horas: agenda, orienta tu pago y resuelve dudas frecuentes."),
]

# WhatsApp: número en formato internacional sin '+' ni espacios.
WHATSAPP_POR_DEFECTO = "51950002588"
INSTAGRAM = "https://www.instagram.com/obstetra_sandy"


def whatsapp_numero() -> str:
    valor = settings.obtener_secreto("MIRANA_WHATSAPP", WHATSAPP_POR_DEFECTO) or ""
    return "".join(c for c in valor if c.isdigit())


def whatsapp_visible() -> str:
    n = whatsapp_numero()
    return f"+{n[:2]} {n[2:5]} {n[5:8]} {n[8:]}" if len(n) == 11 else (f"+{n}" if n else "")


def whatsapp_link(mensaje: str = "Hola, quiero agendar una cita") -> str:
    from urllib.parse import quote

    n = whatsapp_numero()
    return f"https://wa.me/{n}?text={quote(mensaje)}" if n else ""


def direccion() -> str:
    """Dirección exacta (opcional). Se configura con el secreto MIRANA_DIRECCION; si no hay, solo se muestra el distrito."""
    return (settings.obtener_secreto("MIRANA_DIRECCION", "") or "").strip()


def mapa_link() -> str:
    from urllib.parse import quote

    return "https://www.google.com/maps/search/?api=1&query=" + quote(direccion() or UBICACION)


# ---------------------------------------------------------------- medios de pago
YAPE_QR = settings.BASE_DIR / "assets" / "yape_qr.png"


def datos_transferencia() -> dict:
    """Cuenta para transferencias o depósitos. Se muestra SOLO a pacientes con sesión iniciada, en la pantalla de pago."""
    g = lambda k, d: (settings.obtener_secreto(k, d) or "").strip()  # noqa: E731
    return {"banco": g("MIRANA_CUENTA_BANCO", "Interbank"), "tipo": "Cuenta de ahorros",
            "numero": g("MIRANA_CUENTA_NUMERO", "8983422427149"), "titular": g("MIRANA_CUENTA_TITULAR", "Sandy Huanilo"),
            "cci": g("MIRANA_CUENTA_CCI", "")}
