"""Datas dos arquivos diários do ONS e prova de que foram publicados na véspera."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

BRT = timezone(timedelta(hours=-3))


def dia_do_arquivo(nome: str) -> date:
    """O nome é a referência: em 2025-05-31 o ONS publicou a coluna de data em outro formato."""
    return date(*map(int, nome.removesuffix(".parquet").split("_")[-3:]))


def folga_publicacao(chave: str, registro: dict) -> float:
    """Horas entre a publicação e o começo do dia a que o arquivo se refere. Negativo: saiu tarde."""
    d = dia_do_arquivo(chave)
    return (datetime(d.year, d.month, d.day, tzinfo=BRT) - datetime.fromisoformat(registro["publicado_em"])).total_seconds() / 3600
