"""Validação e formatação de CPF (v4).

O CPF é opcional no cadastro do cliente, mas quando informado precisa ser
válido: 11 dígitos + dígitos verificadores. Aceita com ou sem máscara.
Armazenado só com dígitos; a formatação (000.000.000-00) é só exibição.
"""
import re


def clean_cpf(value: str | None) -> str:
    return re.sub(r"\D", "", value or "")


def is_valid_cpf(value: str | None) -> bool:
    """True se o CPF tiver 11 dígitos e os dois dígitos verificadores conferirem."""
    d = clean_cpf(value)
    if len(d) != 11 or len(set(d)) == 1:
        return False
    def check(digits: str, weights: range) -> int:
        total = sum(int(ch) * w for ch, w in zip(digits, weights))
        rest = total % 11
        return 0 if rest < 2 else 11 - rest
    return check(d[:9], range(10, 1, -1)) == int(d[9]) and \
        check(d[:10], range(11, 1, -1)) == int(d[10])


def format_cpf(value: str | None) -> str:
    d = clean_cpf(value)
    if len(d) != 11:
        return value or ""
    return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
