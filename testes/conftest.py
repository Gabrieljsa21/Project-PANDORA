"""Infra dos testes: cada teste que pede `banco` ganha um SQLite novo e
vazio numa pasta temporária. O banco real (`data/pandora.db`) nunca é
aberto pelos testes."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pandora import db  # noqa: E402


@pytest.fixture
def banco(tmp_path, monkeypatch):
    monkeypatch.setattr(db.nucleo, "PASTA_DADOS", str(tmp_path))
    monkeypatch.setattr(db.nucleo, "CAMINHO_BANCO", str(tmp_path / "pandora_teste.db"))
    db.inicializar()
    return db


@pytest.fixture
def xp_curva_fixa(monkeypatch):
    """XP por nível pela curva fixa (sem consultar a Cidade). Sem isso, cada
    crédito de XP numa conta nova sobe dezenas de níveis, cada um abrindo
    ~13 conexões SQLite, e um único claim leva vários segundos."""
    original = db.colecao.xp_necessario_nivel

    def curva_fixa(nivel, guild_id=None, user_id=None):
        return original(nivel)

    monkeypatch.setattr(db.colecao, "xp_necessario_nivel", curva_fixa)
    monkeypatch.setattr(db.combate, "xp_necessario_nivel", curva_fixa)
    return original
