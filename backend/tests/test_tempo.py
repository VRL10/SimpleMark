from datetime import datetime
from zoneinfo import ZoneInfo

from core.integracoes import FUSO_CONSULTAS
from core.tempo import agora_local


def test_agora_local_usa_fuso_das_consultas():
    fuso = ZoneInfo(FUSO_CONSULTAS)
    antes = datetime.now(fuso)

    atual = agora_local().replace(tzinfo=fuso)

    depois = datetime.now(fuso)
    assert antes <= atual <= depois
