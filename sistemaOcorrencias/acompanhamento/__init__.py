"""Acompanhamento de ocorrências e notificações (API somente JSON)."""

from __future__ import annotations

from flask import Flask

from .alertas_regiao import notificar_nova_ocorrencia
from .notificacoes import criar_notificacao
from .rotas import criar_blueprint

__all__ = ["criar_notificacao", "notificar_nova_ocorrencia", "register_acompanhamento"]


def register_acompanhamento(app: Flask) -> None:
    """Registra o Blueprint(prefixo ``/api``) na aplicação."""
    app.register_blueprint(criar_blueprint())
