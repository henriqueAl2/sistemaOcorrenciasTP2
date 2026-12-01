-- Arquivo em UTF-8: sem esta linha, o cliente mysql de um terminal sem UTF-8
-- grava os acentos errados (a tabela Notificação ficaria NotificaÃ§Ã£o).
SET NAMES utf8mb4;

USE sistemaOcorrencias;

-- Demo account used only by this local classroom setup.
INSERT IGNORE INTO Usuario (CPF, nome, email, senha, tipo)
VALUES ('529.982.247-25', 'Usuário de demonstração', 'demo@alertadf.local', '123456', 'user');

INSERT IGNORE INTO Local (codigo, endereco, latitude, longitude)
VALUES (1, 'Asa Norte, Brasília', -15.7571, -47.8825);

INSERT IGNORE INTO tipoOcorrencia (idtipoOcorrencia, nome, descricao, Local_codigo)
VALUES (1, 'Buraco na via', 'Buraco em calçada ou asfalto', 1);

-- The schema trigger creates the matching demo alert on first initialization.
INSERT IGNORE INTO Ocorrencia (
    idOcorrencia, tipo, descricao, data, hora, status,
    Usuario_CPF, Local_codigo, tipoOcorrencia_idtipoOcorrencia
)
VALUES (
    1, 'Buraco na via', 'Exemplo de ocorrência para visualizar o mapa.',
    CURDATE(), NOW(), 'aberta', '529.982.247-25', 1, 1
);
