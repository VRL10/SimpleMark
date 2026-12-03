"""Relógios UTC e local usados pela autenticação e pela agenda."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from core.integracoes import FUSO_CONSULTAS


def agora_utc() -> datetime:
    """Data e hora atuais com fuso UTC.

    Returns:
        datetime: Momento atual com ``tzinfo`` UTC.
    """
    return datetime.now(timezone.utc)


def como_utc(valor: datetime) -> datetime:
    """Garante fuso UTC. O SQLite devolve data sem fuso; o PostgreSQL devolve com fuso.

    Args:
        valor (datetime): Data e hora com ou sem fuso.

    Returns:
        datetime: O mesmo instante em UTC; valores sem fuso são tratados como UTC.
    """
    if valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


def agora_local() -> datetime:
    """Relógio de parede no fuso usado pelas consultas, sem fuso.

    A agenda guarda data e hora sem fuso, do jeito que o profissional digitou.
    Usar o fuso do servidor poderia deslocar a comparação em ambientes como
    Docker e Render, que normalmente executam em UTC.

    Returns:
        datetime: Data e hora de ``FUSO_CONSULTAS``, sem fuso (naive).
    """
    return datetime.now(ZoneInfo(FUSO_CONSULTAS)).replace(tzinfo=None)
