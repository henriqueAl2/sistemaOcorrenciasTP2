from contextlib import contextmanager
from datetime import date
from unittest.mock import MagicMock

import app as main_app
import mysql.connector


def test_home_serves_vue_map_and_navigation():
    client = main_app.app.test_client()
    response = client.get("/")

    assert response.status_code == 200
    assert "AlertaDF" in response.get_data(as_text=True)
    assert "Mapa de ocorrências" in response.get_data(as_text=True)
    assert "/relatorios/" in response.get_data(as_text=True)


def test_home_assets_are_served_by_flask():
    client = main_app.app.test_client()

    vue = client.get("/static/vendor/vue/vue.global.prod.js")
    leaflet = client.get("/static/vendor/leaflet/leaflet.js")
    app_js = client.get("/static/app.js")

    assert vue.status_code == 200
    assert leaflet.status_code == 200
    assert app_js.status_code == 200
    assert "createApp" in app_js.get_data(as_text=True)


def test_health_route_checks_the_database(monkeypatch):
    cursor = MagicMock()
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    monkeypatch.setattr(main_app.gerenciador_db, "conectar", lambda: connection)

    response = main_app.app.test_client().get("/healthz")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "database": "ready"}
    cursor.execute.assert_called_once_with("SELECT 1")


def test_statistics_api_uses_existing_cursor_and_requires_admin_for_private_data():
    rows = {
        "occurrences": [
            {
                "Usuario_CPF": "52998224725",
                "tipo": "Buraco na via",
                "status": "aberta",
                "data": date(2026, 11, 30),
                "endereco": "Asa Norte",
                "latitude": 0,
                "longitude": 0,
            }
        ],
        "users": [{"CPF": "52998224725", "tipo": "user"}],
        "searches": [{"termoPesquisado": "buraco", "regiaoConsultada": "Asa Norte"}],
    }

    class Cursor:
        def execute(self, sql):
            self.sql = sql

        def fetchall(self):
            if "FROM Ocorrencia" in self.sql:
                return rows["occurrences"]
            if "FROM Usuario" in self.sql:
                return rows["users"]
            if "FROM pesquisa" in self.sql:
                return rows["searches"]
            raise AssertionError(f"Unexpected query: {self.sql}")

    @contextmanager
    def get_cursor():
        yield Cursor()

    from estatisticas.rotas import criar_blueprint
    from flask import Flask, session

    test_app = Flask(__name__)
    test_app.config["SECRET_KEY"] = "test-only"
    test_app.register_blueprint(
        criar_blueprint(get_cursor, autorizar_admin=lambda: session.get("is_admin") is True)
    )
    client = test_app.test_client()

    summary = client.get("/api/statistics/summary")
    assert summary.status_code == 200
    assert summary.get_json()["total"] == 1
    assert summary.get_json()["taxa_resolucao"] == 0.0

    private_response = client.get("/api/statistics/users")
    assert private_response.status_code == 403

    with client.session_transaction() as session_data:
        session_data["is_admin"] = True

    users = client.get("/api/statistics/users")
    assert users.status_code == 200
    assert users.get_json()["total_cadastrados"] == 1

    csv_response = client.get("/api/reports/csv")
    pdf_response = client.get("/api/reports/pdf")
    assert csv_response.status_code == 200
    assert csv_response.data.startswith(b"\xef\xbb\xbf")
    assert pdf_response.status_code == 200
    assert pdf_response.data.startswith(b"%PDF")
