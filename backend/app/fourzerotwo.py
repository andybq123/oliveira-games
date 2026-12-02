"""Fallback opcional: FourZeroTwo IMEI decoder (v3).

Usado SOMENTE quando o TAC não existe nas bases locais (Osmocom/MoazEb) e
a chave está configurada. A chave vem apenas do ambiente FOURZEROTWO_API_KEY
— nunca é escrita no código, em arquivos ou no repositório.

Endpoint: GET https://fourzerotwo.si/v1/imei/decode?imei={IMEI}
Header: X-API-Key: <chave>
Custo: 3 decodificações gratuitas por dia; depois US$ 0,012 por consulta,
cobrado mesmo quando o TAC não é encontrado. Por isso o chamador valida o
IMEI (Luhn) antes e só chama aqui após o miss local.
A resposta só identifica marca/modelo/tipo — não verifica roubo, bloqueio,
garantia ou iCloud.
"""
import logging
import os

import httpx

log = logging.getLogger("oliveira.fourzerotwo")

BASE_URL = "https://fourzerotwo.si/v1/imei/decode"


def configured() -> bool:
    return bool(os.environ.get("FOURZEROTWO_API_KEY"))


def decode(imei: str) -> dict | None:
    """Decodifica via FourZeroTwo. Devolve None se não configurado, se o
    TAC não for encontrado ou se a chamada falhar (nunca levanta exceção)."""
    key = os.environ.get("FOURZEROTWO_API_KEY") or ""
    if not key:
        return None
    try:
        r = httpx.get(BASE_URL, params={"imei": imei},
                      headers={"X-API-Key": key}, timeout=20)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        data = r.json()
        result = data.get("result") or data
        brand = (result.get("brand") or "").strip()
        model = (result.get("model") or result.get("model_name") or "").strip()
        if not brand and not model:
            return None
        return {"tac": imei[:8], "brand": brand, "model": model,
                "specs": (result.get("model_code") or result.get("type") or ""),
                "source": "fourzerotwo"}
    except Exception as exc:  # noqa: BLE001 - fallback não pode quebrar a OS
        log.warning("FourZeroTwo falhou para IMEI %s: %s", imei[:8], exc)
        return None
