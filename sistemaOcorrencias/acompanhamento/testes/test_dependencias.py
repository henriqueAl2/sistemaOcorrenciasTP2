"""Teste U de ``_dependencias.py`` no modo script (``app.py`` fora do pacote)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

#: Pasta ``sistemaOcorrencias``, que fica no ``sys.path`` quando o ``app.py`` roda como script.
PASTA_DO_SISTEMA = Path(__file__).resolve().parents[2]
ARQUIVO_DEPENDENCIAS = Path(__file__).resolve().parents[1] / "_dependencias.py"
MODULOS_DE_TOPO = ("database", "dominios")


def test_dependencias_no_modo_script_usa_database_e_dominios_de_topo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fora do pacote, o import relativo falha (``ImportError``) e o
    ``_dependencias`` passa a usar os módulos de topo ``database`` e ``dominios``.
    O módulo é carregado com outro nome, só neste teste;
    nenhuma conexão é aberta, e os módulos de topo saem do ``sys.modules`` no fim.
    """
    monkeypatch.syspath_prepend(str(PASTA_DO_SISTEMA))
    ja_carregados = {
        nome: sys.modules.pop(nome) for nome in MODULOS_DE_TOPO if nome in sys.modules
    }
    especificacao = importlib.util.spec_from_file_location(
        "_dependencias_modo_script", ARQUIVO_DEPENDENCIAS
    )
    assert especificacao is not None and especificacao.loader is not None
    modulo = importlib.util.module_from_spec(especificacao)
    try:
        especificacao.loader.exec_module(modulo)
        assert modulo.get_db_cursor.__module__ == "database"
        assert modulo.DB_CONFIG is sys.modules["database"].DB_CONFIG
        assert modulo.CPF.__module__ == "dominios"
        assert modulo.TextoCurto.__module__ == "dominios"
    finally:
        for nome in MODULOS_DE_TOPO:
            sys.modules.pop(nome, None)
        sys.modules.update(ja_carregados)
