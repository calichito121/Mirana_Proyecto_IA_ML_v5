"""Protección de datos de tarjeta: detecta y oculta números de tarjeta que alguien escriba por error en el chat.

El sistema NO cobra con tarjeta ni guarda datos de tarjeta; los pagos son por Yape o transferencia con verificación manual.
"""
from __future__ import annotations

import re

_SOLO_DIGITOS = re.compile(r"\D+")


def solo_digitos(texto: str) -> str:
    return _SOLO_DIGITOS.sub("", texto or "")


def luhn_valido(numero: str) -> bool:
    """Algoritmo de Luhn: detecta errores de tipeo en números de tarjeta."""
    d = solo_digitos(numero)
    if not 13 <= len(d) <= 19:
        return False
    total = 0
    for i, c in enumerate(reversed(d)):
        n = int(c)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def marca_tarjeta(numero: str) -> str:
    d = solo_digitos(numero)
    if d.startswith("4"):
        return "Visa"
    if re.match(r"^(5[1-5]|2(2[2-9][1-9]|2[3-9]\d|[3-6]\d\d|7[01]\d|720))", d):
        return "Mastercard"
    if d[:2] in ("34", "37"):
        return "American Express"
    if d[:2] in ("36", "38") or d[:3] in ("300", "301", "302", "303", "304", "305"):
        return "Diners Club"
    return "Tarjeta"


def parece_numero_de_tarjeta(texto: str) -> bool:
    """¿El texto contiene algo que parece un número de tarjeta? (13–19 dígitos que pasan Luhn, con espacios o guiones).
    Lo usa miraIA para PROTEGER a la paciente si escribe su tarjeta en el chat."""
    for m in re.finditer(r"(?:\d[ -]?){13,19}", texto or ""):
        if luhn_valido(m.group()):
            return True
    return False


def ocultar_tarjetas(texto: str) -> str:
    """Reemplaza por «[tarjeta oculta]» cualquier número de tarjeta válido (así no queda en pantalla ni en memoria)."""
    return re.sub(r"(?:\d[ -]?){13,19}", lambda m: "[tarjeta oculta]" if luhn_valido(m.group()) else m.group(), texto or "")
