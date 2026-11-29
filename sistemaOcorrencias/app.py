"""Módulo principal da API REST de ocorrências usando Flask e MySQL."""
from flask import Flask, jsonify, redirect
import mysql.connector
from mysql.connector import Error
from flask_cors import CORS


app = Flask(__name__)
CORS(app)

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "SenhaForte123!",
    "database": "sistemaOcorrencias",
}


@app.route("/")
def inicio():
    """Redireciona a raiz diretamente para o endpoint de ocorrências."""
    return redirect("/api/occurrences")

def obter_conexao():
    """Cria e retorna uma conexão ativa com o banco MySQL."""
    return mysql.connector.connect(**DB_CONFIG)


@app.route("/api/occurrences", methods=["GET"])
def listar_ocorrencias():
    """Consulta todas as colunas de Ocorrencia com latitude e longitude."""
    conexao = None
    cursor = None
    try:
        conexao = obter_conexao()
        cursor = conexao.cursor(dictionary=True)

        sql = """
            SELECT
                Ocorrencia.*,
                CAST(Local.latitude AS DOUBLE) AS latitude,
                CAST(Local.longitude AS DOUBLE) AS longitude
            FROM Ocorrencia
            LEFT JOIN Local ON Ocorrencia.Local_codigo = Local.codigo
        """
        cursor.execute(sql)
        ocorrencias = cursor.fetchall()

        # Garante que campos DATE/DATETIME não quebrem o jsonify
        for item in ocorrencias:
            if item.get("data") is not None:
                item["data"] = str(item["data"])
            if item.get("hora") is not None:
                item["hora"] = str(item["hora"])

        return jsonify(ocorrencias), 200

    except Error as erro:
        return jsonify({"erro": f"Falha ao consultar o banco: {erro}"}), 500

    finally:
        if cursor:
            cursor.close()
        if conexao and conexao.is_connected():
            conexao.close()


if __name__ == "__main__":
    app.run(debug=True, port=8000)