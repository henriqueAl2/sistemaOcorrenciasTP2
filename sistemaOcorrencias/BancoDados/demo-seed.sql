-- Arquivo em UTF-8: sem esta linha, o cliente mysql de um terminal sem UTF-8
-- grava os acentos errados (a tabela Notificação ficaria NotificaÃ§Ã£o).
SET NAMES utf8mb4;

USE sistemaOcorrencias;

-- Demo accounts used only by this local classroom setup.
-- 111.444.777-35 is a second user, so alerts and follow-ups can be tested
-- without registering anyone by hand.
INSERT IGNORE INTO Usuario (CPF, nome, email, senha, tipo) VALUES
('529.982.247-25', 'Usuário de demonstração', 'demo@alertadf.local', '123456', 'user'),
('111.444.777-35', 'Vizinha de demonstração', 'vizinha@alertadf.local', 'A1b2C3', 'user');

INSERT IGNORE INTO Local (codigo, endereco, latitude, longitude) VALUES
(1, 'Asa Norte, Brasília', -15.7571, -47.8825),
(2, 'Asa Sul, Brasília', -15.8150, -47.9050),
(3, 'Taguatinga Centro', -15.8330, -48.0560),
(4, 'Ceilândia Centro', -15.8170, -48.1080),
(5, 'Águas Claras', -15.8390, -48.0270),
(6, 'Sudoeste, Brasília', -15.7960, -47.9250);

-- Every type has a description and a location: the type list used by the
-- registration form does not accept either one empty.
INSERT IGNORE INTO tipoOcorrencia (idtipoOcorrencia, nome, descricao, Local_codigo) VALUES
(1, 'Buraco na via', 'Buraco em calçada ou asfalto', 1),
(2, 'Iluminação pública', 'Poste apagado ou piscando', 1),
(3, 'Descarte irregular', 'Lixo ou entulho descartado em local público', 1);

-- The schema trigger creates the matching demo alert for each occurrence.
-- Statuses cover the whole flow, and dates spread over the last weeks so the
-- reports have something to group. Descriptions follow the TextoLongo rules
-- (no period or comma at the end).
INSERT IGNORE INTO Ocorrencia (
    idOcorrencia, tipo, descricao, data, hora, status,
    Usuario_CPF, Local_codigo, tipoOcorrencia_idtipoOcorrencia
) VALUES
(1, 'Buraco na via', 'Exemplo de ocorrência para visualizar o mapa',
    CURDATE(), NOW(), 'aberta', '529.982.247-25', 1, 1),
(2, 'Buraco na via', 'Buraco perto da parada de ônibus, na faixa da direita',
    CURDATE() - INTERVAL 1 DAY, TIMESTAMP(CURDATE() - INTERVAL 1 DAY, '08:15:00'),
    'aberta', '111.444.777-35', 2, 1),
(3, 'Iluminação pública', 'Poste apagado há três noites na quadra comercial',
    CURDATE() - INTERVAL 3 DAY, TIMESTAMP(CURDATE() - INTERVAL 3 DAY, '19:40:00'),
    'Em análise', '529.982.247-25', 3, 2),
(4, 'Descarte irregular', 'Entulho e lixo acumulados na calçada ao lado da feira',
    CURDATE() - INTERVAL 7 DAY, TIMESTAMP(CURDATE() - INTERVAL 7 DAY, '10:05:00'),
    'Em andamento', '111.444.777-35', 4, 3),
(5, 'Iluminação pública', 'Dois postes piscando na avenida principal',
    CURDATE() - INTERVAL 12 DAY, TIMESTAMP(CURDATE() - INTERVAL 12 DAY, '21:10:00'),
    'Resolvida', '529.982.247-25', 5, 2),
(6, 'Buraco na via', 'Buraco tapado pela administração regional',
    CURDATE() - INTERVAL 20 DAY, TIMESTAMP(CURDATE() - INTERVAL 20 DAY, '07:50:00'),
    'Cancelada', '111.444.777-35', 6, 1);
