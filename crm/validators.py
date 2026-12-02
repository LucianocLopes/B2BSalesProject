import re

from django.core.exceptions import ValidationError


def _digitos(valor):
    return re.sub(r"\D", "", valor or "")


def _dv(base, pesos):
    soma = sum(int(d) * p for d, p in zip(base, pesos))
    resto = soma % 11
    return "0" if resto < 2 else str(11 - resto)


def cnpj_valido(valor):
    """Confere os 14 dígitos e os dois dígitos verificadores do CNPJ (aceita máscara)."""
    n = _digitos(valor)
    if len(n) != 14 or n == n[0] * 14:
        return False
    d1 = _dv(n[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    d2 = _dv(n[:12] + d1, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return n[12:] == d1 + d2


def cpf_valido(valor):
    n = _digitos(valor)
    if len(n) != 11 or n == n[0] * 11:
        return False
    d1 = _dv(n[:9], [10, 9, 8, 7, 6, 5, 4, 3, 2])
    d2 = _dv(n[:9] + d1, [11, 10, 9, 8, 7, 6, 5, 4, 3, 2])
    return n[9:] == d1 + d2


def validar_cnpj(valor):
    if valor and not cnpj_valido(valor):
        raise ValidationError("CNPJ inválido. Confira os números digitados.")


def validar_cpf(valor):
    if valor and not cpf_valido(valor):
        raise ValidationError("CPF inválido. Confira os números digitados.")


def validar_inscricao_estadual(valor):
    """Número (com letras e pontuação) ou ISENTO."""
    if not valor:
        return
    if valor.strip().upper() == "ISENTO":
        return
    if not re.fullmatch(r"[0-9A-Za-z./\-]{2,30}", valor.strip()):
        raise ValidationError("Inscrição estadual inválida. Use o número ou ISENTO.")
