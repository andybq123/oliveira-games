"""Evolution API integration (WhatsApp da loja).

Env: EVOLUTION_API_URL, EVOLUTION_API_KEY, EVOLUTION_INSTANCE.
When not configured: never crashes — logs and returns {"ok": False, "reason": "not_configured"}.
Caller (main.py) stores a Notification row as pending in that case.
"""
import logging
import os

import httpx

log = logging.getLogger("oliveira.evolution")


def configured() -> bool:
    return bool(os.environ.get("EVOLUTION_API_URL") and os.environ.get("EVOLUTION_API_KEY")
                and os.environ.get("EVOLUTION_INSTANCE"))


def send_text(number: str, text: str, instance: str | None = None) -> dict:
    """Send a WhatsApp text via Evolution API POST /message/sendText."""
    url = (os.environ.get("EVOLUTION_API_URL") or "").rstrip("/")
    key = os.environ.get("EVOLUTION_API_KEY") or ""
    inst = instance or os.environ.get("EVOLUTION_INSTANCE") or ""
    if not url or not key or not inst:
        log.warning("Evolution API não configurada; mensagem não enviada para %s", number)
        return {"ok": False, "reason": "not_configured"}
    try:
        r = httpx.post(
            f"{url}/message/sendText/{inst}",
            headers={"apikey": key, "Content-Type": "application/json"},
            json={"number": number, "text": text},
            timeout=20,
        )
        r.raise_for_status()
        log.info("Evolution: mensagem enviada para %s (instance %s)", number, inst)
        return {"ok": True, "status": r.status_code, "data": r.json() if r.content else {}}
    except Exception as exc:  # noqa: BLE001 - must not crash OS flow
        log.error("Evolution falhou para %s: %s", number, exc)
        return {"ok": False, "reason": str(exc)}


def os_created_message(name: str, protocol: str, site_url: str) -> str:
    return (
        f"Olá {name}! 👋 Sua ordem de serviço {protocol} foi aberta na Oliveira Games.\n"
        f"Acompanhe o status aqui: {site_url}/acompanhar?protocolo={protocol}\n"
        f"Qualquer dúvida, chame a gente por aqui. 🎮📱"
    )


def os_ready_message(name: str, protocol: str, model: str, site_url: str) -> str:
    return (
        f"Olá {name}! ✅ Seu aparelho está PRONTO para retirada na Oliveira Games.\n"
        f"OS {protocol} — {model}\n"
        f"Travessa Guilherme Krieger Júnior, nº 20, sala 2 – Centro I, Brusque/SC.\n"
        f"Horário: seg–sex 08–18h, sáb 08–15h.\n"
        f"Acompanhe: {site_url}/acompanhar?protocolo={protocol}"
    )
