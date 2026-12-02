"""Consulta de IMEI offline (v3).

Fontes locais (banco TAC, sem custo por consulta):
  1. Osmocom TAC Database — https://tacdb.osmocom.org/ — CC-BY-SA 3.0 (prioridade)
  2. MoazEb tac-database — https://github.com/MoazEb/tac-database — MIT (complementar)

A consulta é feita apenas pelo TAC (primeiros 8 dígitos do IMEI).
Fallback opcional: FourZeroTwo IMEI decoder (ver fourzerotwo.py) — só quando
o TAC não existe nas bases locais E a chave está configurada no ambiente.

Se nenhuma fonte conhecer o TAC, o chamador deve liberar o preenchimento
manual de marca/modelo — nunca bloquear o cadastro da OS.
"""
import logging
import re

from sqlalchemy.orm import Session

from .fourzerotwo import decode as fourzerotwo_decode
from .models import TacDevice

log = logging.getLogger("oliveira.imei")

MANUAL_FILL_MESSAGE = "Aparelho não encontrado pelo IMEI — preencha marca e modelo manualmente"


class ImeiError(ValueError):
    """IMEI inválido (formato) — erro 400."""


class TacNotFound(LookupError):
    """TAC desconhecido em todas as fontes — erro 404 + preenchimento manual."""


def luhn_check_digit(first14: str) -> str:
    """Dígito verificador Luhn dos primeiros 14 dígitos do IMEI."""
    total = 0
    for i, ch in enumerate(first14):
        d = int(ch)
        if i % 2 == 1:  # dobra todo segundo dígito (posição 2, 4, ... da esquerda)
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - (total % 10)) % 10)


def validate_imei(imei: str) -> str:
    """Valida o IMEI: 15 dígitos + Luhn. Devolve só os dígitos.

    IMEISV (14 dígitos, sem dígito verificador) não é aceito para decode:
    sem o dígito não dá para validar a digitação.
    """
    digits = re.sub(r"\D", "", imei or "")
    if len(digits) != 15:
        raise ImeiError("IMEI deve ter 15 dígitos.")
    if luhn_check_digit(digits[:14]) != digits[14]:
        raise ImeiError("IMEI inválido (dígito verificador não confere). Confira os números digitados.")
    return digits


def tac_of(imei: str) -> str:
    return validate_imei(imei)[:8]


def lookup_local(db: Session, imei: str) -> dict | None:
    """Busca o TAC no banco local. Devolve None quando desconhecido."""
    tac = tac_of(imei)
    row = db.query(TacDevice).filter(TacDevice.tac == tac).first()
    if not row:
        return None
    return {"tac": row.tac, "brand": row.brand, "model": row.model,
            "specs": row.specs or "", "source": row.source}


def decode_imei(db: Session, imei: str, allow_remote: bool = True) -> dict:
    """Decodifica um IMEI: Osmocom -> MoazEb (banco local) -> FourZeroTwo.

    Retorna {"tac", "brand", "model", "specs", "source"}.
    Levanta ImeiError (400) para IMEI inválido e TacNotFound (404) quando
    nenhuma fonte conhece o TAC — nesse caso, preencher manualmente.
    """
    digits = validate_imei(imei)
    local = lookup_local(db, digits)
    if local:
        return local
    if allow_remote:
        remote = fourzerotwo_decode(digits)
        if remote:
            return remote
    raise TacNotFound(MANUAL_FILL_MESSAGE)


# ---------- parsing das bases completas (usado pelo import + testes) ----------

def parse_osmocom_csv(path: str) -> dict:
    """Lê o CSV da Osmocom. Colunas por posição: tac, marca, modelo, ...

    A primeira linha do arquivo é um comentário de licença (ignorada) e o
    cabeçalho tem a coluna 'name' duplicada — por isso o parse é posicional.
    Retorna {tac: (brand, model, specs)}.
    """
    import csv
    out = {}
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        for row in csv.reader(f):
            if not row or not row[0].isdigit() or len(row[0]) != 8:
                continue
            brand = row[1].strip() if len(row) > 1 else ""
            model = row[2].strip() if len(row) > 2 else ""
            if brand and model:
                out[row[0]] = (brand, model, "")
    return out


def _moazeb_model(brand: str, specs: str) -> str:
    first = (specs or "").split(",")[0].strip()
    toks = first.split()
    drop = {brand.upper(), "XIAOMI"}
    while toks and toks[0].upper().rstrip(".") in drop:
        toks.pop(0)
    model = " ".join(toks).title().replace("Iphone", "iPhone")
    return model or first


def parse_moazeb_csv(path: str) -> dict:
    """Lê o tac_full.csv do MoazEb. Colunas: Brand, TAC, SPECS.
    Retorna {tac: (brand, model, specs)}.
    """
    import csv
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            tac = (row.get("TAC") or "").strip()
            if len(tac) != 8 or not tac.isdigit():
                continue
            brand = (row.get("Brand") or "").strip()
            specs = (row.get("SPECS") or "").strip()
            if not brand:
                continue
            out[tac] = (brand, _moazeb_model(brand, specs), specs[:500])
    return out


def merge_tac_maps(osmocom: dict, moazeb: dict) -> dict:
    """Une as duas bases: Osmocom tem prioridade em caso de conflito."""
    merged = dict(moazeb)
    merged.update(osmocom)
    return merged
