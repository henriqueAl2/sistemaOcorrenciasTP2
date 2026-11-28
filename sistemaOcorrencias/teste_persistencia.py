"""Suíte de testes unitários para os repositórios de persistência (CRUD)."""
from unittest.mock import MagicMock
import pytest

from dominios import CPF, Email, Senha, TextoCurto, TipoUsuario, Data, TextoLongo, TipoNotificacao
from entidades import Local, Usuario, Ocorrencia, TipoOcorrencia, Alerta, Notificacao, AlertaRegiao, Pesquisa, Acompanhamento
from persistencia import ConexaoMySQL, LocalRepositorio, UsuarioRepositorio, OcorrenciaRepositorio, TipoOcorrenciaRepositorio, AlertaRepositorio, NotificacaoRepositorio, AlertaRegiaoRepositorio, PesquisaRepositorio, AcompanhamentoRepositorio


@pytest.fixture
def conexao_mock() -> tuple[MagicMock, MagicMock, MagicMock]:
    """Cria mocks encadeados para ConexaoMySQL -> conexao -> cursor."""
    gerenciador = MagicMock(spec=ConexaoMySQL)
    conexao = MagicMock()
    cursor = MagicMock()

    gerenciador.conectar.return_value.__enter__.return_value = conexao
    conexao.cursor.return_value.__enter__.return_value = cursor
    return gerenciador, conexao, cursor


# ==============================================================================
# TESTES DE UsuarioRepositorio (Tabela `Usuario`: CPF, nome, email, senha, tipo)
# ==============================================================================


def test_usuario_criar_executa_insert_e_commit(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve inserir um Usuario válido no banco e confirmar a transação."""
    gerenciador, conexao, cursor = conexao_mock
    repo = UsuarioRepositorio(gerenciador)

    usuario = Usuario(
        cpf=CPF("529.982.247-25"),
        nome=TextoCurto("Maria Silva"),
        email=Email("maria@exemplo.com"),
        senha=Senha("A1b2c3"),
        tipo=TipoUsuario("user"),
    )

    repo.criar(usuario)

    cursor.execute.assert_called_once()
    sql_executado, params = cursor.execute.call_args[0]
    assert "INSERT INTO Usuario" in sql_executado
    assert params == (
        "529.982.247-25",
        "Maria Silva",
        "maria@exemplo.com",
        "A1b2c3",
        "user",
    )
    conexao.commit.assert_called_once()


def test_usuario_criar_rejeita_tipo_invalido(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve lançar TypeError se o argumento não for instância de Usuario."""
    gerenciador, _, _ = conexao_mock
    repo = UsuarioRepositorio(gerenciador)

    with pytest.raises(TypeError):
        repo.criar("usuario_invalido")  # type: ignore[arg-type]


def test_usuario_buscar_por_cpf_existente(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve buscar pelo CPF e reconstruir a entidade Usuario com seus domínios."""
    gerenciador, _, cursor = conexao_mock
    cursor.fetchone.return_value = {
        "CPF": "529.982.247-25",
        "nome": "Maria Silva",
        "email": "maria@exemplo.com",
        "senha": "A1b2c3",
        "tipo": "admin",
    }
    repo = UsuarioRepositorio(gerenciador)

    resultado = repo.buscar_por_cpf(CPF("529.982.247-25"))

    assert isinstance(resultado, Usuario)
    assert str(resultado.cpf) == "529.982.247-25"
    assert str(resultado.nome) == "Maria Silva"
    assert str(resultado.email) == "maria@exemplo.com"
    assert str(resultado.senha) == "A1b2c3"
    assert str(resultado.tipo) == "admin"


def test_usuario_buscar_por_cpf_inexistente(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve retornar None quando o CPF não existir no banco."""
    gerenciador, _, cursor = conexao_mock
    cursor.fetchone.return_value = None
    repo = UsuarioRepositorio(gerenciador)

    assert repo.buscar_por_cpf(CPF("529.982.247-25")) is None


def test_usuario_buscar_por_cpf_rejeita_tipo_invalido(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve lançar TypeError ao buscar com string bruta em vez de CPF."""
    gerenciador, _, _ = conexao_mock
    repo = UsuarioRepositorio(gerenciador)

    with pytest.raises(TypeError):
        repo.buscar_por_cpf("529.982.247-25")  # type: ignore[arg-type]


def test_usuario_listar_todos(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve retornar lista de entidades Usuario reconstruídas."""
    gerenciador, _, cursor = conexao_mock
    cursor.fetchall.return_value = [
        {
            "CPF": "529.982.247-25",
            "nome": "Maria Silva",
            "email": "maria@exemplo.com",
            "senha": "A1b2c3",
            "tipo": "user",
        }
    ]
    repo = UsuarioRepositorio(gerenciador)

    usuarios = repo.listar_todos()

    assert len(usuarios) == 1
    assert isinstance(usuarios[0], Usuario)
    assert str(usuarios[0].nome) == "Maria Silva"


def test_usuario_atualizar_e_deletar(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve retornar True quando UPDATE ou DELETE afetar registros e False caso contrário."""
    gerenciador, conexao, cursor = conexao_mock
    repo = UsuarioRepositorio(gerenciador)
    usuario = Usuario(
        cpf=CPF("529.982.247-25"),
        nome=TextoCurto("Maria Atualizada"),
        email=Email("maria@exemplo.com"),
        senha=Senha("A1b2c3"),
        tipo=TipoUsuario("admin"),
    )

    cursor.rowcount = 1
    assert repo.atualizar(usuario) is True
    assert repo.deletar(CPF("529.982.247-25")) is True
    assert conexao.commit.call_count == 2

    cursor.rowcount = 0
    assert repo.atualizar(usuario) is False
    assert repo.deletar(CPF("529.982.247-25")) is False


# ==============================================================================
# TESTES DE LocalRepositorio (Tabela `Local`: codigo, endereco, latitude, longitude, imagem)
# ==============================================================================


def test_local_criar_executa_insert_e_commit(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve inserir um Local válido no banco e confirmar a transação."""
    gerenciador, conexao, cursor = conexao_mock
    repo = LocalRepositorio(gerenciador)
    local = Local(
        nome=TextoCurto("Asa Norte Quadra 102"),
        coordenadas=TextoCurto("Setor Comercial Norte"),
    )

    repo.criar(codigo=1, local=local, imagem=b"bytes_imagem")

    cursor.execute.assert_called_once()
    sql_executado, params = cursor.execute.call_args[0]
    assert "INSERT INTO Local" in sql_executado
    assert params[0] == 1
    assert "Asa Norte Quadra 102" in params
    assert b"bytes_imagem" in params
    conexao.commit.assert_called_once()


def test_local_criar_rejeita_tipo_invalido(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve lançar TypeError se local não for instância de Local."""
    gerenciador, _, _ = conexao_mock
    repo = LocalRepositorio(gerenciador)

    with pytest.raises(TypeError):
        repo.criar(codigo=1, local="Asa Norte")  # type: ignore[arg-type]


def test_local_buscar_por_codigo_existente_e_inexistente(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve reconstruir Local quando encontrado e retornar None quando ausente."""
    gerenciador, _, cursor = conexao_mock
    repo = LocalRepositorio(gerenciador)

    cursor.fetchone.return_value = {
        "codigo": 1,
        "endereco": "Asa Norte Quadra 102",
        "latitude": "Setor Comercial Norte",
        "longitude": "Setor Comercial Norte",
        "imagem": None,
    }
    encontrado = repo.buscar_por_codigo(1)
    assert isinstance(encontrado, Local)
    assert str(encontrado.nome) == "Asa Norte Quadra 102"

    cursor.fetchone.return_value = None
    assert repo.buscar_por_codigo(999) is None


def test_local_listar_atualizar_e_deletar(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve listar tuplas (codigo, Local), atualizar e deletar registros."""
    gerenciador, _, cursor = conexao_mock
    repo = LocalRepositorio(gerenciador)
    local = Local(
        nome=TextoCurto("Asa Sul Quadra 305"),
        coordenadas=TextoCurto("Setor Comercial Sul"),
    )

    cursor.fetchall.return_value = [
        {
            "codigo": 2,
            "endereco": "Asa Sul Quadra 305",
            "latitude": "Setor Comercial Sul",
            "longitude": "Setor Comercial Sul",
            "imagem": None,
        }
    ]
    lista = repo.listar_todos()
    assert len(lista) == 1
    assert lista[0][0] == 2
    assert isinstance(lista[0][1], Local)

    cursor.rowcount = 1
    assert repo.atualizar(codigo=2, local=local) is True
    assert repo.deletar(codigo=2) is True

    cursor.rowcount = 0
    assert repo.atualizar(codigo=999, local=local) is False
    assert repo.deletar(codigo=999) is False

# ==============================================================================
# TESTES DE TipoOcorrenciaRepositorio
# (Tabela `tipoOcorrencia`: idtipoOcorrencia, nome, descricao, Local_codigo)
# ==============================================================================


def test_tipo_ocorrencia_criar_executa_insert_e_commit(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve inserir um TipoOcorrencia válido no banco e confirmar a transação."""
    gerenciador, conexao, cursor = conexao_mock
    repo = TipoOcorrenciaRepositorio(gerenciador)
    tipo = TipoOcorrencia(
        nome=TextoCurto("Buraco na via"),
        descricao=TextoLongo("Buraco no asfalto que dificulta o transito"),
    )

    repo.criar(id_tipo_ocorrencia=1, tipo_ocorrencia=tipo, local_codigo=10)

    cursor.execute.assert_called_once()
    sql_executado, params = cursor.execute.call_args[0]
    assert "INSERT INTO tipoOcorrencia" in sql_executado
    assert params == (
        1,
        "Buraco na via",
        "Buraco no asfalto que dificulta o transito",
        10,
    )
    conexao.commit.assert_called_once()


def test_tipo_ocorrencia_criar_rejeita_tipo_invalido(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve lançar TypeError se tipo_ocorrencia não for instância de TipoOcorrencia."""
    gerenciador, _, _ = conexao_mock
    repo = TipoOcorrenciaRepositorio(gerenciador)

    with pytest.raises(TypeError):
        repo.criar(
            id_tipo_ocorrencia=1,
            tipo_ocorrencia="Buraco",  # type: ignore[arg-type]
            local_codigo=10,
        )


def test_tipo_ocorrencia_buscar_por_id_existente_e_inexistente(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve reconstruir TipoOcorrencia quando encontrado e retornar None quando ausente."""
    gerenciador, _, cursor = conexao_mock
    repo = TipoOcorrenciaRepositorio(gerenciador)

    cursor.fetchone.return_value = {
        "idtipoOcorrencia": 1,
        "nome": "Buraco na via",
        "descricao": "Buraco no asfalto que dificulta o transito",
        "Local_codigo": 10,
    }
    encontrado = repo.buscar_por_id(1)
    assert isinstance(encontrado, TipoOcorrencia)
    assert str(encontrado.nome) == "Buraco na via"

    cursor.fetchone.return_value = None
    assert repo.buscar_por_id(999) is None


def test_tipo_ocorrencia_listar_atualizar_e_deletar(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve listar tuplas (id, TipoOcorrencia, local_codigo), atualizar e deletar."""
    gerenciador, _, cursor = conexao_mock
    repo = TipoOcorrenciaRepositorio(gerenciador)
    tipo = TipoOcorrencia(
        nome=TextoCurto("Iluminacao publica"),
        descricao=TextoLongo("Poste com lampada queimada na avenida"),
    )

    cursor.fetchall.return_value = [
        {
            "idtipoOcorrencia": 2,
            "nome": "Iluminacao publica",
            "descricao": "Poste com lampada queimada na avenida",
            "Local_codigo": 10,
        }
    ]
    lista = repo.listar_todos()
    assert len(lista) == 1
    assert lista[0][0] == 2
    assert isinstance(lista[0][1], TipoOcorrencia)
    assert lista[0][2] == 10

    cursor.rowcount = 1
    assert repo.atualizar(2, tipo, local_codigo=10) is True
    assert repo.deletar(2) is True

    cursor.rowcount = 0
    assert repo.atualizar(999, tipo, local_codigo=10) is False
    assert repo.deletar(999) is False


# ==============================================================================
# TESTES DE OcorrenciaRepositorio
# (Tabela `Ocorrencia` - PK composta: idOcorrencia, tipoOcorrencia_idtipoOcorrencia)
# ==============================================================================


def test_ocorrencia_criar_executa_insert_e_commit(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve inserir uma Ocorrencia válida com chaves estrangeiras e confirmar transação."""
    gerenciador, conexao, cursor = conexao_mock
    repo = OcorrenciaRepositorio(gerenciador)
    ocorrencia = Ocorrencia(
        tipo=TextoCurto("Buraco na via"),
        descricao=TextoLongo("Buraco grande proximo ao meio fio"),
        data=Data("28/11/2026"),
        localizacao=TextoCurto("Asa Norte Quadra 102"),
    )

    repo.criar(
        id_ocorrencia=100,
        ocorrencia=ocorrencia,
        usuario_cpf=CPF("529.982.247-25"),
        local_codigo=10,
        id_tipo_ocorrencia=1,
        hora="2026-11-28 20:10:00",
        status=TextoCurto("aberta"),
    )

    cursor.execute.assert_called_once()
    sql_executado, params = cursor.execute.call_args[0]
    assert "INSERT INTO Ocorrencia" in sql_executado
    assert params[0] == 100
    assert "Buraco na via" in params
    assert "2026-11-28" in params
    assert "529.982.247-25" in params
    assert 10 in params
    assert 1 in params
    conexao.commit.assert_called_once()


def test_ocorrencia_criar_rejeita_tipos_invalidos(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve lançar TypeError se ocorrencia ou usuario_cpf tiverem tipos inválidos."""
    gerenciador, _, _ = conexao_mock
    repo = OcorrenciaRepositorio(gerenciador)
    ocorrencia = Ocorrencia(
        tipo=TextoCurto("Buraco na via"),
        descricao=TextoLongo("Buraco grande proximo ao meio fio"),
        data=Data("28/11/2026"),
        localizacao=TextoCurto("Asa Norte Quadra 102"),
    )

    with pytest.raises(TypeError):
        repo.criar(
            id_ocorrencia=100,
            ocorrencia="ocorrencia_invalida",  # type: ignore[arg-type]
            usuario_cpf=CPF("529.982.247-25"),
            local_codigo=10,
            id_tipo_ocorrencia=1,
        )

    with pytest.raises(TypeError):
        repo.criar(
            id_ocorrencia=100,
            ocorrencia=ocorrencia,
            usuario_cpf="529.982.247-25",  # type: ignore[arg-type]
            local_codigo=10,
            id_tipo_ocorrencia=1,
        )


def test_ocorrencia_buscar_por_id_composto_existente_e_inexistente(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve buscar pela PK composta (idOcorrencia, tipoOcorrencia_idtipoOcorrencia)."""
    gerenciador, _, cursor = conexao_mock
    repo = OcorrenciaRepositorio(gerenciador)

    cursor.fetchone.return_value = {
        "idOcorrencia": 100,
        "tipo": "Buraco na via",
        "descricao": "Buraco grande proximo ao meio fio",
        "data": "2026-11-28",
        "hora": "2026-11-28 20:10:00",
        "status": "aberta",
        "Usuario_CPF": "529.982.247-25",
        "Local_codigo": 10,
        "tipoOcorrencia_idtipoOcorrencia": 1,
        "endereco": "Asa Norte Quadra 102",
    }
    encontrada = repo.buscar_por_id(id_ocorrencia=100, id_tipo_ocorrencia=1)
    assert isinstance(encontrada, Ocorrencia)
    assert str(encontrada.tipo) == "Buraco na via"
    assert str(encontrada.data) == "28/11/2026"

    cursor.fetchone.return_value = None
    assert repo.buscar_por_id(id_ocorrencia=999, id_tipo_ocorrencia=1) is None


def test_ocorrencia_listar_atualizar_e_deletar(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve listar todas as ocorrências, atualizar e deletar pela PK composta."""
    gerenciador, _, cursor = conexao_mock
    repo = OcorrenciaRepositorio(gerenciador)
    ocorrencia = Ocorrencia(
        tipo=TextoCurto("Buraco na via"),
        descricao=TextoLongo("Buraco sinalizado pela equipe"),
        data=Data("28/11/2026"),
        localizacao=TextoCurto("Asa Norte Quadra 102"),
    )

    cursor.fetchall.return_value = [
        {
            "idOcorrencia": 100,
            "tipo": "Buraco na via",
            "descricao": "Buraco sinalizado pela equipe",
            "data": "2026-11-28",
            "endereco": "Asa Norte Quadra 102",
        }
    ]
    lista = repo.listar_todas()
    assert len(lista) == 1
    assert lista[0][0] == 100
    assert isinstance(lista[0][1], Ocorrencia)

    cursor.rowcount = 1
    assert (
        repo.atualizar(
            id_ocorrencia=100,
            id_tipo_ocorrencia=1,
            ocorrencia=ocorrencia,
            status=TextoCurto("resolvida"),
        )
        is True
    )
    assert repo.deletar(id_ocorrencia=100, id_tipo_ocorrencia=1) is True

    cursor.rowcount = 0
    assert (
        repo.atualizar(
            id_ocorrencia=999,
            id_tipo_ocorrencia=1,
            ocorrencia=ocorrencia,
        )
        is False
    )
    assert repo.deletar(id_ocorrencia=999, id_tipo_ocorrencia=1) is False

# ==============================================================================
# TESTES DE AlertaRepositorio
# (Tabela `alerta`: idalerta, mensagem, dataHora, lida,
#  tipoOcorrencia_idtipoOcorrencia, Ocorrencia_idOcorrencia)
# ==============================================================================


def test_alerta_criar_executa_insert_e_commit(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve inserir um Alerta válido no banco e confirmar a transação."""
    gerenciador, conexao, cursor = conexao_mock
    repo = AlertaRepositorio(gerenciador)
    alerta = Alerta(
        regiao=TextoCurto("Asa Norte"),
        tipo_ocorrencia=TextoCurto("Buraco na via"),
        tipo_notificacao=TipoNotificacao("nao"),
    )

    repo.criar(
        id_alerta=10,
        alerta=alerta,
        id_tipo_ocorrencia=1,
        id_ocorrencia=100,
        data_hora="2026-11-28 20:30:00",
    )

    cursor.execute.assert_called_once()
    sql_executado, params = cursor.execute.call_args[0]
    assert "INSERT INTO alerta" in sql_executado
    assert params[0] == 10
    assert "Buraco na via" in params
    assert "2026-11-28 20:30:00" in params
    assert "nao" in params
    assert 1 in params
    assert 100 in params
    conexao.commit.assert_called_once()


def test_alerta_criar_rejeita_tipo_invalido(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve lançar TypeError se alerta não for instância de Alerta."""
    gerenciador, _, _ = conexao_mock
    repo = AlertaRepositorio(gerenciador)

    with pytest.raises(TypeError):
        repo.criar(
            id_alerta=10,
            alerta="alerta_invalido",  # type: ignore[arg-type]
            id_tipo_ocorrencia=1,
            id_ocorrencia=100,
        )


def test_alerta_buscar_por_id_existente_e_inexistente(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve reconstruir Alerta quando encontrado e retornar None quando ausente."""
    gerenciador, _, cursor = conexao_mock
    repo = AlertaRepositorio(gerenciador)

    cursor.fetchone.return_value = {
        "idalerta": 10,
        "mensagem": "Buraco na via",
        "dataHora": "2026-11-28 20:30:00",
        "lida": "sim",
        "tipoOcorrencia_idtipoOcorrencia": 1,
        "Ocorrencia_idOcorrencia": 100,
        "endereco": "Asa Norte",
    }
    encontrado = repo.buscar_por_id(10)
    assert isinstance(encontrado, Alerta)
    assert str(encontrado.tipo_ocorrencia) == "Buraco na via"
    assert str(encontrado.tipo_notificacao) == "sim"

    cursor.fetchone.return_value = None
    assert repo.buscar_por_id(999) is None


def test_alerta_listar_atualizar_status_e_deletar(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve listar alertas, atualizar status lida ('sim'/'nao') e deletar."""
    gerenciador, _, cursor = conexao_mock
    repo = AlertaRepositorio(gerenciador)

    cursor.fetchall.return_value = [
        {
            "idalerta": 10,
            "mensagem": "Buraco na via",
            "lida": "nao",
            "endereco": "Asa Norte",
        }
    ]
    lista = repo.listar_todos()
    assert len(lista) == 1
    assert lista[0][0] == 10
    assert isinstance(lista[0][1], Alerta)

    cursor.rowcount = 1
    assert repo.atualizar_status_leitura(10, TipoNotificacao("sim")) is True
    assert repo.deletar(10) is True

    cursor.rowcount = 0
    assert repo.atualizar_status_leitura(999, TipoNotificacao("sim")) is False
    assert repo.deletar(999) is False

    with pytest.raises(TypeError):
        repo.atualizar_status_leitura(10, "sim")  # type: ignore[arg-type]


# ==============================================================================
# TESTES DE NotificacaoRepositorio
# (Tabela `Notificação`: idNotificação, mensagem, dataHora, lida, Usuario_CPF)
# ==============================================================================


def test_notificacao_criar_executa_insert_e_commit(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve inserir uma Notificacao válida no banco e confirmar a transação."""
    gerenciador, conexao, cursor = conexao_mock
    repo = NotificacaoRepositorio(gerenciador)
    notificacao = Notificacao(
        destinatario=CPF("529.982.247-25"),
        mensagem=TextoLongo("Status atualizado para em andamento"),
        data_envio=Data("28/11/2026"),
        tipo_notificacao=TipoNotificacao("nao"),
    )

    repo.criar(
        id_notificacao=50,
        notificacao=notificacao,
        data_hora="2026-11-28 20:35:00",
    )

    cursor.execute.assert_called_once()
    sql_executado, params = cursor.execute.call_args[0]
    assert "INSERT INTO `Notificação`" in sql_executado
    assert params == (
        50,
        "Status atualizado para em andamento",
        "2026-11-28 20:35:00",
        "nao",
        "529.982.247-25",
    )
    conexao.commit.assert_called_once()


def test_notificacao_criar_rejeita_tipo_invalido(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve lançar TypeError se notificacao não for instância de Notificacao."""
    gerenciador, _, _ = conexao_mock
    repo = NotificacaoRepositorio(gerenciador)

    with pytest.raises(TypeError):
        repo.criar(
            id_notificacao=50,
            notificacao="notificacao_invalida",  # type: ignore[arg-type]
        )


def test_notificacao_buscar_por_id_existente_e_inexistente(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve reconstruir Notificacao quando encontrada e retornar None quando ausente."""
    gerenciador, _, cursor = conexao_mock
    repo = NotificacaoRepositorio(gerenciador)

    cursor.fetchone.return_value = {
        "idNotificação": 50,
        "mensagem": "Status atualizado para em andamento",
        "dataHora": "2026-11-28 20:35:00",
        "lida": "sim",
        "Usuario_CPF": "529.982.247-25",
    }
    encontrada = repo.buscar_por_id(50)
    assert isinstance(encontrada, Notificacao)
    assert str(encontrada.destinatario) == "529.982.247-25"
    assert str(encontrada.mensagem) == "Status atualizado para em andamento"
    assert str(encontrada.data_envio) == "28/11/2026"
    assert str(encontrada.tipo_notificacao) == "sim"

    cursor.fetchone.return_value = None
    assert repo.buscar_por_id(999) is None


def test_notificacao_listar_por_usuario_atualizar_e_deletar(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve listar notificações do CPF, atualizar status lida e deletar."""
    gerenciador, _, cursor = conexao_mock
    repo = NotificacaoRepositorio(gerenciador)
    cpf_usuario = CPF("529.982.247-25")

    cursor.fetchall.return_value = [
        {
            "idNotificação": 50,
            "mensagem": "Status atualizado",
            "dataHora": "2026-11-28 20:35:00",
            "lida": "nao",
            "Usuario_CPF": "529.982.247-25",
        }
    ]
    lista = repo.listar_por_usuario(cpf_usuario)
    assert len(lista) == 1
    assert lista[0][0] == 50
    assert isinstance(lista[0][1], Notificacao)

    cursor.rowcount = 1
    assert repo.atualizar_status_leitura(50, TipoNotificacao("sim")) is True
    assert repo.deletar(50) is True

    cursor.rowcount = 0
    assert repo.atualizar_status_leitura(999, TipoNotificacao("sim")) is False
    assert repo.deletar(999) is False

    with pytest.raises(TypeError):
        repo.listar_por_usuario("529.982.247-25")  # type: ignore[arg-type]

# ==============================================================================
# TESTES DE PesquisaRepositorio
# (Tabela `pesquisa`: idpesquisa, termoPesquisado, regiaoConsultada, dataHora,
#  alerta_idalerta, Notificação_idNotificação)
# ==============================================================================


def test_pesquisa_criar_executa_insert_e_commit(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve inserir uma Pesquisa válida com suas FKs e confirmar a transação."""
    gerenciador, conexao, cursor = conexao_mock
    repo = PesquisaRepositorio(gerenciador)
    pesquisa = Pesquisa(
        termo=TextoCurto("Buraco na via"),
        regiao=TextoCurto("Asa Norte"),
        data=Data("28/11/2026"),
    )

    repo.criar(
        id_pesquisa=5,
        pesquisa=pesquisa,
        alerta_id=10,
        notificacao_id=50,
        data_hora="2026-11-28 20:40:00",
    )

    cursor.execute.assert_called_once()
    sql_executado, params = cursor.execute.call_args[0]
    assert "INSERT INTO pesquisa" in sql_executado
    assert params == (
        5,
        "Buraco na via",
        "Asa Norte",
        "2026-11-28 20:40:00",
        10,
        50,
    )
    conexao.commit.assert_called_once()


def test_pesquisa_criar_rejeita_tipo_invalido(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve lançar TypeError se pesquisa não for instância de Pesquisa."""
    gerenciador, _, _ = conexao_mock
    repo = PesquisaRepositorio(gerenciador)

    with pytest.raises(TypeError):
        repo.criar(
            id_pesquisa=5,
            pesquisa="pesquisa_invalida",  # type: ignore[arg-type]
            alerta_id=10,
            notificacao_id=50,
        )


def test_pesquisa_buscar_por_id_existente_e_inexistente(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve reconstruir Pesquisa quando encontrada e retornar None quando ausente."""
    gerenciador, _, cursor = conexao_mock
    repo = PesquisaRepositorio(gerenciador)

    cursor.fetchone.return_value = {
        "idpesquisa": 5,
        "termoPesquisado": "Buraco na via",
        "regiaoConsultada": "Asa Norte",
        "dataHora": "2026-11-28 20:40:00",
        "alerta_idalerta": 10,
        "Notificação_idNotificação": 50,
    }
    encontrada = repo.buscar_por_id(5)
    assert isinstance(encontrada, Pesquisa)
    assert str(encontrada.termo) == "Buraco na via"
    assert str(encontrada.regiao) == "Asa Norte"
    assert str(encontrada.data) == "28/11/2026"

    cursor.fetchone.return_value = None
    assert repo.buscar_por_id(999) is None


def test_pesquisa_listar_atualizar_e_deletar(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve listar pesquisas, atualizar e deletar registros."""
    gerenciador, _, cursor = conexao_mock
    repo = PesquisaRepositorio(gerenciador)
    pesquisa = Pesquisa(
        termo=TextoCurto("Iluminacao"),
        regiao=TextoCurto("Asa Sul"),
        data=Data("28/11/2026"),
    )

    cursor.fetchall.return_value = [
        {
            "idpesquisa": 5,
            "termoPesquisado": "Iluminacao",
            "regiaoConsultada": "Asa Sul",
            "dataHora": "2026-11-28 20:40:00",
        }
    ]
    lista = repo.listar_todas()
    assert len(lista) == 1
    assert lista[0][0] == 5
    assert isinstance(lista[0][1], Pesquisa)

    cursor.rowcount = 1
    assert repo.atualizar(5, pesquisa) is True
    assert repo.deletar(5) is True

    cursor.rowcount = 0
    assert repo.atualizar(999, pesquisa) is False
    assert repo.deletar(999) is False


# ==============================================================================
# TESTES DE AcompanhamentoRepositorio
# (Tabela `Acompanhamento` - PK composta: idAcompanhamento, Usuario_CPF)
# ==============================================================================


def test_acompanhamento_criar_executa_insert_e_commit(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve inserir um Acompanhamento válido e confirmar a transação."""
    gerenciador, conexao, cursor = conexao_mock
    repo = AcompanhamentoRepositorio(gerenciador)

    usuario = Usuario(
        cpf=CPF("529.982.247-25"),
        nome=TextoCurto("Maria Silva"),
        email=Email("maria@exemplo.com"),
        senha=Senha("A1b2c3"),
        tipo=TipoUsuario("user"),
    )
    ocorrencia = Ocorrencia(
        tipo=TextoCurto("Buraco na via"),
        descricao=TextoLongo("Buraco grande proximo ao meio fio"),
        data=Data("28/11/2026"),
        localizacao=TextoCurto("Asa Norte Quadra 102"),
    )
    acompanhamento = Acompanhamento(
        usuario=usuario,
        ocorrencia=ocorrencia,
        notificacao_ativa=TipoNotificacao("sim"),
    )

    repo.criar(
        id_acompanhamento=7,
        acompanhamento=acompanhamento,
        data_inicio=Data("28/11/2026"),
    )

    cursor.execute.assert_called_once()
    sql_executado, params = cursor.execute.call_args[0]
    assert "INSERT INTO Acompanhamento" in sql_executado
    assert params == (7, "2026-11-28", "529.982.247-25")
    conexao.commit.assert_called_once()


def test_acompanhamento_criar_rejeita_tipos_invalidos(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve lançar TypeError se acompanhamento ou data_inicio forem inválidos."""
    gerenciador, _, _ = conexao_mock
    repo = AcompanhamentoRepositorio(gerenciador)

    with pytest.raises(TypeError):
        repo.criar(
            id_acompanhamento=7,
            acompanhamento="invalido",  # type: ignore[arg-type]
            data_inicio=Data("28/11/2026"),
        )


def test_acompanhamento_buscar_listar_atualizar_e_deletar(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve buscar pela PK composta, listar por CPF, atualizar data e deletar."""
    gerenciador, _, cursor = conexao_mock
    repo = AcompanhamentoRepositorio(gerenciador)
    cpf_usuario = CPF("529.982.247-25")

    cursor.fetchone.return_value = {
        "idAcompanhamento": 7,
        "dataInicio": "2026-11-28",
        "Usuario_CPF": "529.982.247-25",
    }
    registro = repo.buscar_por_id(7, cpf_usuario)
    assert registro is not None
    assert registro["idAcompanhamento"] == 7
    assert registro["dataInicio"] == "28/11/2026"

    cursor.fetchone.return_value = None
    assert repo.buscar_por_id(999, cpf_usuario) is None

    cursor.fetchall.return_value = [
        {
            "idAcompanhamento": 7,
            "dataInicio": "2026-11-28",
            "Usuario_CPF": "529.982.247-25",
        }
    ]
    lista = repo.listar_por_usuario(cpf_usuario)
    assert len(lista) == 1
    assert lista[0]["Usuario_CPF"] == "529.982.247-25"

    cursor.rowcount = 1
    assert repo.atualizar_data_inicio(7, cpf_usuario, Data("29/11/2026")) is True
    assert repo.deletar(7, cpf_usuario) is True

    cursor.rowcount = 0
    assert repo.atualizar_data_inicio(999, cpf_usuario, Data("29/11/2026")) is False
    assert repo.deletar(999, cpf_usuario) is False


# ==============================================================================
# TESTES DE AlertaRegiaoRepositorio
# (Tabela `AlertaRegiao`: idAlertaRegiao, latitudeCentro, longitudeCentro,
#  raioKM, Usuario_CPF)
# ==============================================================================


def test_alerta_regiao_criar_executa_insert_e_commit(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve inserir um AlertaRegiao válido no banco e confirmar a transação."""
    gerenciador, conexao, cursor = conexao_mock
    repo = AlertaRegiaoRepositorio(gerenciador)
    alerta_regiao = AlertaRegiao(
        usuario=CPF("529.982.247-25"),
        regiao=TextoCurto("15.7634, 47.8705"),
        tipo_ocorrencia=TextoCurto("Buraco na via"),
        tipo_notificacao=TipoNotificacao("sim"),
    )

    repo.criar(id_alerta_regiao=3, alerta_regiao=alerta_regiao, raio_km=5)

    cursor.execute.assert_called_once()
    sql_executado, params = cursor.execute.call_args[0]
    assert "INSERT INTO AlertaRegiao" in sql_executado
    assert params[0] == 3
    assert 5 in params
    assert "529.982.247-25" in params
    conexao.commit.assert_called_once()


def test_alerta_regiao_criar_rejeita_tipo_invalido(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve lançar TypeError se alerta_regiao não for instância de AlertaRegiao."""
    gerenciador, _, _ = conexao_mock
    repo = AlertaRegiaoRepositorio(gerenciador)

    with pytest.raises(TypeError):
        repo.criar(
            id_alerta_regiao=3,
            alerta_regiao="invalido",  # type: ignore[arg-type]
            raio_km=5,
        )


def test_alerta_regiao_buscar_listar_atualizar_e_deletar(
    conexao_mock: tuple[MagicMock, MagicMock, MagicMock],
) -> None:
    """Deve buscar por ID, listar por usuário, atualizar raioKM e deletar."""
    gerenciador, _, cursor = conexao_mock
    repo = AlertaRegiaoRepositorio(gerenciador)
    cpf_usuario = CPF("529.982.247-25")

    cursor.fetchone.return_value = {
        "idAlertaRegiao": 3,
        "latitudeCentro": "15.7634",
        "longitudeCentro": "47.8705",
        "raioKM": 5,
        "Usuario_CPF": "529.982.247-25",
    }
    encontrado = repo.buscar_por_id(3)
    assert isinstance(encontrado, AlertaRegiao)
    assert str(encontrado.usuario) == "529.982.247-25"
    assert "15.7634" in str(encontrado.regiao)

    cursor.fetchone.return_value = None
    assert repo.buscar_por_id(999) is None

    cursor.fetchall.return_value = [
        {
            "idAlertaRegiao": 3,
            "latitudeCentro": "15.7634",
            "longitudeCentro": "47.8705",
            "raioKM": 5,
            "Usuario_CPF": "529.982.247-25",
        }
    ]
    lista = repo.listar_por_usuario(cpf_usuario)
    assert len(lista) == 1
    assert lista[0][0] == 3
    assert isinstance(lista[0][1], AlertaRegiao)
    assert lista[0][2] == 5

    cursor.rowcount = 1
    assert repo.atualizar_raio(3, novo_raio_km=10) is True
    assert repo.deletar(3) is True

    cursor.rowcount = 0
    assert repo.atualizar_raio(999, novo_raio_km=10) is False
    assert repo.deletar(999) is False