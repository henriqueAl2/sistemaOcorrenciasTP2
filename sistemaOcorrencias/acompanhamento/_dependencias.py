"""Único ponto de .acompanhamento que importa ``database.py`` e ``dominios.py``.

Permite rodar a aplicação tanto como pacote (``python -m sistemaOcorrencias.app``)
quanto como script, com ``sistemaOcorrencias`` no ``sys.path``.
"""

from __future__ import annotations

try:
    from ..database import DB_CONFIG, get_db_cursor
    from ..dominios import CPF, TextoCurto
except ImportError:  # app.py executado como script, fora do pacote
    from database import DB_CONFIG, get_db_cursor  # type: ignore[no-redef]
    from dominios import CPF, TextoCurto  # type: ignore[no-redef]

__all__ = ["CPF", "DB_CONFIG", "TextoCurto", "get_db_cursor"]
