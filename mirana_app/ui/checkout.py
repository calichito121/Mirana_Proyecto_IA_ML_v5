"""Caja de pago: Yape (QR del consultorio) o transferencia bancaria, con verificación de la obstetra.

La paciente paga fuera de la aplicación (escaneando el QR o transfiriendo) e INFORMA el código de operación. El pago queda «en verificación»
y la cita se confirma cuando la obstetra lo aprueba. No se piden ni se guardan datos de tarjeta.
"""
from __future__ import annotations

import streamlit as st

from config import marca
from modules import pagos, riesgo
from modules.permisos import AccesoDenegado
from modules.seguridad import ErrorValidacion

ETIQUETA_METODO = {"yape": "💜 Yape", "transferencia": "🏦 Transferencia bancaria"}


def _instrucciones(metodo: str, monto: int) -> None:
    if metodo == "yape":
        a, b = st.columns([1, 1.3])
        if marca.YAPE_QR.exists():
            a.image(str(marca.YAPE_QR), caption="Escanea con la app de Yape", width=260)
        b.markdown(f"**Cómo pagar con Yape**\n\n1. Abre Yape y escanea el QR.\n2. Ingresa el monto exacto: **{pagos.fmt(monto)}**.\n"
                   "3. Confirma el pago y copia el **número de operación** que aparece en tu comprobante.\n4. Escríbelo abajo y pulsa «Ya pagué».")
    else:
        d = marca.datos_transferencia()
        st.markdown(f"**Cómo pagar por transferencia**\n\n1. Desde tu banca por internet o app, transfiere **{pagos.fmt(monto)}** a esta cuenta:")
        filas = [f"**Banco:** {d['banco']}", f"**Tipo:** {d['tipo']}", f"**N.° de cuenta:** `{d['numero']}`", f"**Titular:** {d['titular']}"]
        if d["cci"]:
            filas.append(f"**CCI (otros bancos):** `{d['cci']}`")
        st.info("  \n".join(filas))
        st.markdown("2. Copia el **número de operación** de tu constancia.\n3. Escríbelo abajo y pulsa «Ya pagué».")


def formulario_seguro(conn, actor, cita_id: int, modalidad: str, metodo: str, monto: int, clave: str) -> dict | None:
    """Muestra cómo pagar y recibe el código de operación. Devuelve el resultado de `pagos.reportar_pago` o None."""
    with st.container(border=True):
        st.markdown(f"**Pago con {pagos.METODOS[metodo]}** · {pagos.fmt(monto)}")
        _instrucciones(metodo, monto)
        with st.form(f"form_pago_{clave}", clear_on_submit=True):
            codigo = st.text_input("Número de operación", max_chars=20, placeholder="Ej.: 12345678",
                                   help="Aparece en el comprobante de Yape o de tu banco. Lo verifica la obstetra.")
            enviar = st.form_submit_button(f"Ya pagué {pagos.fmt(monto)}")
    if not enviar:
        return None
    try:
        return pagos.reportar_pago(conn, actor, cita_id, modalidad, metodo, codigo)
    except (ErrorValidacion, AccesoDenegado) as exc:
        st.error(str(exc))
        return None


def mostrar_resultado(conn, actor, res: dict) -> None:
    st.success(f"✅ Recibimos tu aviso de pago de {pagos.fmt(res['monto'])} (operación {res['referencia']}). "
               "La obstetra lo verificará y confirmará tu cita. Te avisaremos en «Mis pagos» y en «Mis citas». "
               f"Referencia interna: {res['comprobante']}.")


def pagar_cita(conn, actor, cita_id: int, clave: str) -> None:
    """Pantalla completa para pagar una cita: modalidad -> método -> instrucciones y número de operación."""
    ya = st.session_state.get(f"pago_ok_{clave}")
    if ya:
        mostrar_resultado(conn, actor, ya)
        return
    op = pagos.opciones(conn, actor, cita_id)
    if op["en_verificacion"]:
        st.info("⏳ Tu pago está **en verificación**: la obstetra lo revisará y confirmará tu cita pronto.")
        return
    if not op["modalidades"]:
        st.info("Esta cita no tiene pagos pendientes. ✅")
        return
    st.markdown(f"**Total de la cita:** {pagos.fmt(op['total'])}" + (f" · ya pagaste {pagos.fmt(op['neto'])}" if op["neto"] else ""))
    if op["obligatorio"]:
        c = conn.execute("SELECT * FROM citas WHERE id=?", (cita_id,)).fetchone()
        from datetime import datetime
        r = riesgo.evaluar(conn, c["paciente_id"], datetime.strptime(c["inicio"], "%Y-%m-%d %H:%M:%S"), c["canal"], c["reprogramaciones"],
                           excluir_cita_id=cita_id)
        motivo = f" (influye: {', '.join(r['factores'])})" if r["factores"] else ""
        st.warning(f"Para confirmar esta cita se requiere un **adelanto de al menos {op['deposito_pct']} %**{motivo}.")
    nombres = {"adelanto": "Adelanto", "completo": "Pago completo", "saldo": "Saldo pendiente"}
    mod = st.radio("¿Cómo quieres pagar?", list(op["modalidades"]), format_func=lambda k: f"{nombres[k]} · {pagos.fmt(op['modalidades'][k])}",
                   key=f"mod_{clave}", horizontal=True)
    metodo = st.radio("Método de pago", list(ETIQUETA_METODO), format_func=ETIQUETA_METODO.get, key=f"met_{clave}", horizontal=True)
    res = formulario_seguro(conn, actor, cita_id, mod, metodo, op["modalidades"][mod], clave)
    if res is not None:
        st.session_state[f"pago_ok_{clave}"] = res
        mostrar_resultado(conn, actor, res)
    if op["en_consultorio"]:
        if st.button("Prefiero pagar en el consultorio", key=f"consu_{clave}"):
            try:
                pagos.elegir_pago_en_consultorio(conn, actor, cita_id)
            except (ErrorValidacion, AccesoDenegado) as exc:
                st.error(str(exc))
            else:
                st.success("Listo. Tu cita queda pendiente de confirmación y pagarás en el consultorio.")
