"""WhatsApp a clientes de Salva Energy con plantillas aprobadas (Twilio Content API).

Power Automate deja un mensaje en la cola "whatsapp-clientes" de la cuenta de
almacenamiento de esta Function App, con este formato:

    {"tipo": "cierre", "telefono": "3001234567", "nombre": "Juan Pérez"}
    {"tipo": "etapa",  "telefono": "3001234567", "nombre": "Juan Pérez", "etapa": "Área de Diseño"}

- "cierre": agradecimiento + enlace del formulario (plantilla salva_cierre_negocio).
- "etapa":  aviso de la etapa en que va el proyecto (plantilla salva_avance_etapa).

Variables de entorno opcionales:
  PLANTILLA_CIERRE_SID, PLANTILLA_ETAPA_SID  (si no están, se usan las de abajo)
  TWILIO_WHATSAPP_FROM, TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN
"""

import json
import logging
import os
import re

import requests

log = logging.getLogger("clientes_whatsapp")

PLANTILLA_CIERRE = "HXa87f7e793c7d1d329b1f8e6d725fa2d3"
PLANTILLA_ETAPA = "HX9b41bf71a06ec9440e0169d766d94d15"


def _cfg(nombre, defecto=None):
    v = os.getenv(nombre)
    return v if v not in (None, "") else defecto


def normalizar_telefono(tel):
    """Deja el número como whatsapp:+57XXXXXXXXXX (Colombia por defecto)."""
    tel = str(tel or "").strip()
    if tel.lower().startswith("whatsapp:"):
        tel = tel[9:]
    tiene_mas = tel.startswith("+")
    digitos = re.sub(r"\D", "", tel)
    if not digitos:
        raise ValueError("Teléfono vacío")
    if not tiene_mas:
        if len(digitos) == 10:
            digitos = "57" + digitos
        elif not digitos.startswith("57"):
            digitos = "57" + digitos
    return "whatsapp:+" + digitos


def enviar_plantilla(telefono, content_sid, variables):
    sid, tok = _cfg("TWILIO_ACCOUNT_SID"), _cfg("TWILIO_AUTH_TOKEN")
    r = requests.post(
        f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
        auth=(sid, tok), timeout=30,
        data={"From": _cfg("TWILIO_WHATSAPP_FROM"),
              "To": normalizar_telefono(telefono),
              "ContentSid": content_sid,
              "ContentVariables": json.dumps(variables, ensure_ascii=False)})
    if r.status_code >= 300:
        raise RuntimeError(f"Twilio respondió {r.status_code}: {r.text[:300]}")
    return r.json().get("sid")


def procesar(mensaje):
    datos = json.loads(mensaje) if isinstance(mensaje, str) else mensaje
    tipo = (datos.get("tipo") or "etapa").strip().lower()
    nombre = (datos.get("nombre") or "cliente").strip()
    telefono = datos.get("telefono")

    if tipo == "cierre":
        sid = enviar_plantilla(telefono, _cfg("PLANTILLA_CIERRE_SID", PLANTILLA_CIERRE),
                               {"1": nombre})
    else:
        etapa = (datos.get("etapa") or "").strip()
        if not etapa:
            raise ValueError("Falta la etapa")
        sid = enviar_plantilla(telefono, _cfg("PLANTILLA_ETAPA_SID", PLANTILLA_ETAPA),
                               {"1": nombre, "2": etapa})
    log.info("WhatsApp %s enviado a %s (%s)", tipo, nombre, sid)
    return sid
