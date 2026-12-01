"""API REST do Sistema de Registro e Acompanhamento de Ocorrências."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import math
import os
import secrets
from typing import Any

from flask import Flask, jsonify, render_template, request, session
from mysql.connector import Error
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv()

from database import get_db_cursor
from admin_reports import register_admin_reports

try:
    from estatisticas.rotas import criar_blueprint as criar_blueprint_estatisticas
except ModuleNotFoundError as erro:
    # The core app has its own /api/statistics endpoint if this blueprint is absent.
    if erro.name != "estatisticas.rotas":
        raise
    criar_blueprint_estatisticas = None

from dominios import (
    CPF,
    Data,
    Email,
    Senha,
    TextoCurto,
    TextoLongo,
    TipoNotificacao,
    TipoUsuario,
)
from entidades import (
    Acompanhamento,
    AlertaRegiao,
    Local,
    Ocorrencia,
    Pesquisa,
    TipoOcorrencia,
    Usuario,
)
from persistencia import (
    AcompanhamentoRepositorio,
    AlertaRegiaoRepositorio,
    ConexaoMySQL,
    LocalRepositorio,
    NotificacaoRepositorio,
    OcorrenciaRepositorio,
    PesquisaRepositorio,
    TipoOcorrenciaRepositorio,
    UsuarioRepositorio,
)

app = Flask(__name__)
if criar_blueprint_estatisticas is not None:
    app.register_blueprint(
        criar_blueprint_estatisticas(
            get_db_cursor,
            autorizar_admin=lambda: session.get("is_admin") is True,
        )
    )

DB_CONFIG: dict[str, Any] = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", "3306")),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", "sistemaOcorrencias"),
}

admin_password_hash = os.environ.get("ALERTADF_ADMIN_PASSWORD_HASH", "")
if not admin_password_hash and os.environ.get("ALERTADF_ADMIN_PASSWORD"):
    admin_password_hash = generate_password_hash(
        os.environ["ALERTADF_ADMIN_PASSWORD"], method="pbkdf2:sha256"
    )

app.config.update(
    SECRET_KEY=os.environ.get("ALERTADF_SECRET_KEY") or secrets.token_hex(32),
    ADMIN_PASSWORD_HASH=admin_password_hash,
    DB_HOST=DB_CONFIG["host"],
    DB_PORT=DB_CONFIG["port"],
    DB_USER=DB_CONFIG["user"],
    DB_PASSWORD=DB_CONFIG["password"],
    DB_NAME=DB_CONFIG["database"],
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)
register_admin_reports(app, register_home=False)

gerenciador_db = ConexaoMySQL(DB_CONFIG)
usuario_repo = UsuarioRepositorio(gerenciador_db)
local_repo = LocalRepositorio(gerenciador_db)
tipo_repo = TipoOcorrenciaRepositorio(gerenciador_db)
ocorrencia_repo = OcorrenciaRepositorio(gerenciador_db)
notificacao_repo = NotificacaoRepositorio(gerenciador_db)
pesquisa_repo = PesquisaRepositorio(gerenciador_db)
acompanhamento_repo = AcompanhamentoRepositorio(gerenciador_db)
alerta_regiao_repo = AlertaRegiaoRepositorio(gerenciador_db)


@app.get("/")
def home() -> Any:
    """Serve the Vue map as the unified application home page."""
    return render_template("index.html")


@app.get("/healthz")
def healthz() -> tuple[Any, int]:
    """Report readiness only after the configured MySQL database responds."""
    try:
        with gerenciador_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        return jsonify({"status": "ok", "database": "ready"}), 200
    except Error:
        return jsonify({"status": "unavailable", "database": "unavailable"}), 503


@app.after_request
def adicionar_cabecalhos_cors(response: Any) -> Any:
    """Libera requisições CORS do frontend sem depender de pacotes externos."""
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type,Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,DELETE,OPTIONS"
    return response


# ==============================================================================
# PADRONIZAÇÃO DE REGIÃO E CÁLCULO GEOESPACIAL (GPS)
# ==============================================================================


def normalizar_regiao(regiao_bruta: str | None) -> str:
    """Padroniza o nome da região para agrupamento e estatísticas."""
    if not regiao_bruta or not str(regiao_bruta).strip():
        return "Regiao Nao Informada"
    return " ".join(str(regiao_bruta).strip().title().split())


def distancia_km_haversine(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> float:
    """Calcula a distância em quilômetros entre duas coordenadas GPS."""
    raio_terra_km = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lon / 2) ** 2
    )
    return raio_terra_km * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


def _serializar_linha(linha: dict[str, Any]) -> dict[str, Any]:
    """Converte tipos não-JSON (Decimal, date, datetime) para tipos nativos."""
    convertido: dict[str, Any] = {}
    for chave, valor in linha.items():
        if isinstance(valor, Decimal):
            convertido[chave] = float(valor)
        elif hasattr(valor, "isoformat"):
            convertido[chave] = str(valor)
        else:
            convertido[chave] = valor
    return convertido


# ==============================================================================
# 1. OCORRÊNCIAS + GPS + MAPA (GET, POST, PUT, DELETE)
# ==============================================================================


@app.route("/api/occurrences", methods=["GET"])
def listar_ocorrencias() -> tuple[Any, int]:
    """Lista ocorrências do mapa com filtro opcional por região, tipo ou raio GPS."""
    termo = request.args.get("q", "").strip()
    regiao_filtro = request.args.get("regiao", "").strip()
    lat_centro = request.args.get("lat", type=float)
    lng_centro = request.args.get("lng", type=float)
    raio_km = request.args.get("raio_km", type=float)

    try:
        with gerenciador_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute("SELECT * FROM vw_ocorrencias_mapa")
                registros: list[dict[str, Any]] = cursor.fetchall()  # type: ignore[assignment]

        resultados: list[dict[str, Any]] = []
        for reg in registros:
            item = _serializar_linha(reg)
            item["regiao_padronizada"] = normalizar_regiao(item.get("endereco"))

            if termo and termo.lower() not in (
                f"{item.get('tipo', '')} {item.get('descricao', '')}".lower()
            ):
                continue

            if regiao_filtro and normalizar_regiao(regiao_filtro) not in item["regiao_padronizada"]:
                continue

            if (
                lat_centro is not None
                and lng_centro is not None
                and raio_km is not None
                and item.get("latitude") is not None
                and item.get("longitude") is not None
            ):
                dist = distancia_km_haversine(
                    lat_centro,
                    lng_centro,
                    float(item["latitude"]),
                    float(item["longitude"]),
                )
                if dist > raio_km:
                    continue
                item["distancia_km"] = round(dist, 3)

            resultados.append(item)

        # Registra pesquisa para o relatório administrativo quando houver filtro
        if termo or regiao_filtro:
            try:
                pesquisa_ent = Pesquisa(
                    termo=TextoCurto((termo or "Consulta mapa")[:45]),
                    regiao=TextoCurto(normalizar_regiao(regiao_filtro)[:45]),
                    data=Data(datetime.now().strftime("%d/%m/%Y")),
                )
                pesquisa_repo.criar(
                    id_pesquisa=0,  # ou omitir se AUTO_INCREMENT
                    pesquisa=pesquisa_ent,
                    alerta_id=None,  # type: ignore[arg-type]
                    notificacao_id=None,  # type: ignore[arg-type]
                    data_hora=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                )
            except (ValueError, Error):
                pass  # Falha no log de pesquisa não bloqueia a consulta

        return jsonify(resultados), 200

    except Error as erro:
        return jsonify({"erro": f"Erro ao consultar ocorrencias: {erro}"}), 500


@app.route("/api/occurrences", methods=["POST"])
def criar_ocorrencia_com_gps() -> tuple[Any, int]:
    """
    Fluxo completo: Valida domínios -> Salva Local com GPS -> Salva Ocorrencia
    -> Trigger gera Alerta automaticamente no MySQL.
    """
    dados = request.get_json(silent=True) or {}
    try:
        cpf_dom = CPF(str(dados.get("usuario_cpf", "")))
        tipo_dom = TextoCurto(str(dados.get("tipo", "")))
        descricao_dom = TextoLongo(str(dados.get("descricao", "")))
        regiao_padrao = normalizar_regiao(dados.get("endereco", "Localizacao GPS"))
        endereco_dom = TextoCurto(regiao_padrao[:45])

        data_entrada = dados.get("data") or datetime.now().strftime("%d/%m/%Y")
        if "-" in str(data_entrada):
            data_entrada = datetime.strptime(str(data_entrada), "%Y-%m-%d").strftime("%d/%m/%Y")
        data_dom = Data(str(data_entrada))

        latitude = float(str(dados["latitude"]).replace(",", "."))
        longitude = float(str(dados["longitude"]).replace(",", "."))
        id_tipo_ocorrencia = int(dados.get("tipo_ocorrencia_id", 1))

        # 1. Cria o Local GPS via LocalRepositorio
        coord_str = f"{abs(latitude)} {abs(longitude)}"[:45]
        local_ent = Local(nome=endereco_dom, coordenadas=TextoCurto(coord_str))
        local_codigo = local_repo.criar(codigo=None, local=local_ent)

        # Garante coordenadas exatas com sinal (DECIMAL) na tabela Local
        with gerenciador_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(
                    "UPDATE Local SET latitude = %s, longitude = %s WHERE codigo = %s",
                    (latitude, longitude, local_codigo),
                )
            conexao.commit()

        # 2. Cria a Ocorrencia via camada de persistência (dispara trigger de alerta)
        ocorrencia_ent = Ocorrencia(
            tipo=tipo_dom,
            descricao=descricao_dom,
            data=data_dom,
            localizacao=endereco_dom,
        )
        with gerenciador_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO Ocorrencia (
                        tipo, descricao, data, hora, status,
                        Usuario_CPF, Local_codigo, tipoOcorrencia_idtipoOcorrencia
                    )
                    VALUES (%s, %s, %s, NOW(), 'aberta', %s, %s, %s)
                    """,
                    (
                        str(ocorrencia_ent.tipo),
                        str(ocorrencia_ent.descricao),
                        datetime.strptime(str(ocorrencia_ent.data), "%d/%m/%Y").strftime("%Y-%m-%d"),
                        str(cpf_dom),
                        local_codigo,
                        id_tipo_ocorrencia,
                    ),
                )
                id_ocorrencia = int(cursor.lastrowid or 0)
            conexao.commit()

        return jsonify(
            {
                "id": id_ocorrencia,
                "local_codigo": local_codigo,
                "regiao": regiao_padrao,
                "latitude": latitude,
                "longitude": longitude,
                "status": "aberta",
            }
        ), 201

    except (KeyError, ValueError, TypeError) as erro:
        return jsonify({"erro": f"Dados invalidos: {erro}"}), 400
    except Error as erro:
        return jsonify({"erro": f"Erro de banco de dados: {erro}"}), 500


@app.route("/api/occurrences/<int:id_ocorrencia>", methods=["PUT"])
def atualizar_ocorrencia(id_ocorrencia: int) -> tuple[Any, int]:
    """
    Atualiza ocorrência/status via OcorrenciaRepositorio.
    Quando o status muda, a trigger `trg_after_update_ocorrencia_notificacao`
    dispara notificações automaticamente para o autor e seguidores.
    """
    dados = request.get_json(silent=True) or {}
    try:
        id_tipo = int(dados.get("tipo_ocorrencia_id", 1))
        atual = ocorrencia_repo.buscar_por_id(id_ocorrencia, id_tipo)
        if atual is None:
            return jsonify({"erro": "Ocorrencia nao encontrada."}), 404

        novo_tipo = TextoCurto(dados["tipo"]) if "tipo" in dados else atual.tipo
        nova_desc = TextoLongo(dados["descricao"]) if "descricao" in dados else atual.descricao
        novo_status = TextoCurto(dados.get("status", "aberta"))

        ocorrencia_atualizada = Ocorrencia(
            tipo=novo_tipo,
            descricao=nova_desc,
            data=atual.data,
            localizacao=atual.localizacao,
        )
        sucesso = ocorrencia_repo.atualizar(
            id_ocorrencia=id_ocorrencia,
            id_tipo_ocorrencia=id_tipo,
            ocorrencia=ocorrencia_atualizada,
            status=novo_status,
        )
        if not sucesso:
            return jsonify({"erro": "Nenhuma alteracao aplicada."}), 400

        return jsonify({"id": id_ocorrencia, "status": str(novo_status)}), 200

    except (ValueError, TypeError) as erro:
        return jsonify({"erro": f"Dados invalidos: {erro}"}), 400
    except Error as erro:
        return jsonify({"erro": f"Erro de banco de dados: {erro}"}), 500


@app.route("/api/occurrences/<int:id_ocorrencia>", methods=["DELETE"])
def deletar_ocorrencia(id_ocorrencia: int) -> tuple[Any, int]:
    """Remove uma ocorrência pelo ID e tipoOcorrencia_idtipoOcorrencia."""
    id_tipo = request.args.get("tipo_ocorrencia_id", default=1, type=int)
    try:
        if ocorrencia_repo.deletar(id_ocorrencia, id_tipo):
            return jsonify({"mensagem": "Ocorrencia removida com sucesso."}), 200
        return jsonify({"erro": "Ocorrencia nao encontrada."}), 404
    except Error as erro:
        return jsonify({"erro": f"Erro ao deletar ocorrencia: {erro}"}), 500


# ==============================================================================
# 2. CRUD DE USUÁRIOS E TIPOS DE OCORRÊNCIA (ADMIN)
# ==============================================================================


@app.route("/api/users", methods=["POST"])
def criar_usuario() -> tuple[Any, int]:
    """Cadastra um novo usuário validando CPF, Email, Senha e TipoUsuario."""
    dados = request.get_json(silent=True) or {}
    try:
        usuario = Usuario(
            cpf=CPF(str(dados["cpf"])),
            nome=TextoCurto(str(dados["nome"])),
            email=Email(str(dados["email"])),
            senha=Senha(str(dados["senha"])),
            tipo=TipoUsuario(str(dados.get("tipo", "user"))),
        )
        usuario_repo.criar(usuario)
        return jsonify({"cpf": str(usuario.cpf), "nome": str(usuario.nome)}), 201
    except (KeyError, ValueError, TypeError) as erro:
        return jsonify({"erro": f"Dados invalidos: {erro}"}), 400
    except Error as erro:
        return jsonify({"erro": f"Erro ao salvar usuario: {erro}"}), 500


@app.route("/api/users/<cpf>", methods=["PUT", "DELETE"])
def gerenciar_usuario(cpf: str) -> tuple[Any, int]:
    """Atualiza ou remove um usuário pelo CPF."""
    try:
        cpf_dom = CPF(cpf)
        if request.method == "DELETE":
            if usuario_repo.deletar(cpf_dom):
                return jsonify({"mensagem": "Usuario removido."}), 200
            return jsonify({"erro": "Usuario nao encontrado."}), 404

        dados = request.get_json(silent=True) or {}
        existente = usuario_repo.buscar_por_cpf(cpf_dom)
        if existente is None:
            return jsonify({"erro": "Usuario nao encontrado."}), 404

        atualizado = Usuario(
            cpf=cpf_dom,
            nome=TextoCurto(dados["nome"]) if "nome" in dados else existente.nome,
            email=Email(dados["email"]) if "email" in dados else existente.email,
            senha=Senha(dados["senha"]) if "senha" in dados else existente.senha,
            tipo=TipoUsuario(dados["tipo"]) if "tipo" in dados else existente.tipo,
        )
        usuario_repo.atualizar(atualizado)
        return jsonify({"cpf": str(cpf_dom), "nome": str(atualizado.nome)}), 200
    except (ValueError, TypeError) as erro:
        return jsonify({"erro": f"Dados invalidos: {erro}"}), 400
    except Error as erro:
        return jsonify({"erro": f"Erro de banco: {erro}"}), 500


@app.route("/api/occurrence-types", methods=["GET", "POST"])
def gerenciar_tipos_ocorrencia() -> tuple[Any, int]:
    """Lista ou cadastra categorias de ocorrência (Administrador)."""
    try:
        if request.method == "GET":
            tipos = [
                {
                    "id": tid,
                    "nome": str(ent.nome),
                    "descricao": str(ent.descricao),
                    "local_codigo": loc_cod,
                }
                for tid, ent, loc_cod in tipo_repo.listar_todos()
            ]
            return jsonify(tipos), 200

        dados = request.get_json(silent=True) or {}
        novo_tipo = TipoOcorrencia(
            nome=TextoCurto(str(dados["nome"])),
            descricao=TextoLongo(str(dados["descricao"])),
        )
        with gerenciador_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO tipoOcorrencia (nome, descricao, Local_codigo) VALUES (%s, %s, %s)",
                    (str(novo_tipo.nome), str(novo_tipo.descricao), dados.get("local_codigo")),
                )
                novo_id = int(cursor.lastrowid or 0)
            conexao.commit()
        return jsonify({"id": novo_id, "nome": str(novo_tipo.nome)}), 201
    except (KeyError, ValueError, TypeError) as erro:
        return jsonify({"erro": f"Dados invalidos: {erro}"}), 400
    except Error as erro:
        return jsonify({"erro": f"Erro de banco: {erro}"}), 500


# ==============================================================================
# 3. ACOMPANHAMENTO, NOTIFICAÇÕES E ESTATÍSTICAS/RELATÓRIOS
# ==============================================================================


@app.route("/api/follow", methods=["POST"])
def ativar_acompanhamento() -> tuple[Any, int]:
    """Inscreve o usuário para receber notificações de atualizações."""
    dados = request.get_json(silent=True) or {}
    try:
        cpf_dom = CPF(str(dados["usuario_cpf"]))
        usuario = usuario_repo.buscar_por_cpf(cpf_dom)
        if usuario is None:
            return jsonify({"erro": "Usuario nao encontrado."}), 404

        ocorrencia_dummy = Ocorrencia(
            tipo=TextoCurto("Acompanhamento"),
            descricao=TextoLongo("Inscricao em notificacoes do sistema"),
            data=Data(datetime.now().strftime("%d/%m/%Y")),
            localizacao=TextoCurto("Sistema"),
        )
        acomp = Acompanhamento(
            usuario=usuario,
            ocorrencia=ocorrencia_dummy,
            notificacao_ativa=TipoNotificacao("sim"),
        )
        with gerenciador_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO Acompanhamento (dataInicio, Usuario_CPF) VALUES (CURDATE(), %s)",
                    (str(acomp.usuario.cpf),),
                )
                acomp_id = int(cursor.lastrowid or 0)
            conexao.commit()
        return jsonify({"id": acomp_id, "usuario_cpf": str(cpf_dom)}), 201
    except (KeyError, ValueError, TypeError) as erro:
        return jsonify({"erro": f"Dados invalidos: {erro}"}), 400
    except Error as erro:
        return jsonify({"erro": f"Erro de banco: {erro}"}), 500


@app.route("/api/notifications/<cpf>", methods=["GET"])
def listar_notificacoes_usuario(cpf: str) -> tuple[Any, int]:
    """Retorna todas as notificações geradas pelas triggers para o CPF."""
    try:
        cpf_dom = CPF(cpf)
        lista = [
            {
                "id": nid,
                "mensagem": str(ent.mensagem),
                "data_envio": str(ent.data_envio),
                "lida": str(ent.tipo_notificacao),
            }
            for nid, ent in notificacao_repo.listar_por_usuario(cpf_dom)
        ]
        return jsonify(lista), 200
    except ValueError as erro:
        return jsonify({"erro": str(erro)}), 400
    except Error as erro:
        return jsonify({"erro": f"Erro de banco: {erro}"}), 500


@app.route("/api/statistics", methods=["GET"])
def obter_estatisticas() -> tuple[Any, int]:
    """Retorna estatísticas por região padronizada e resumo administrativo."""
    try:
        with gerenciador_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute("SELECT * FROM vw_estatisticas_regiao")
                por_regiao = [_serializar_linha(r) for r in cursor.fetchall()]  # type: ignore[arg-type]

                cursor.execute("SELECT * FROM vw_relatorio_administrativo")
                resumo_raw = cursor.fetchone()
                resumo = _serializar_linha(resumo_raw) if resumo_raw else {}  # type: ignore[arg-type]

        for item in por_regiao:
            item["regiao"] = normalizar_regiao(item.get("regiao"))

        return jsonify({"resumo": resumo, "por_regiao": por_regiao}), 200
    except Error as erro:
        return jsonify({"erro": f"Erro ao gerar estatisticas: {erro}"}), 500


if __name__ == "__main__":
    app.run(
        debug=os.environ.get("FLASK_DEBUG", "0") == "1",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8001")),
    )
