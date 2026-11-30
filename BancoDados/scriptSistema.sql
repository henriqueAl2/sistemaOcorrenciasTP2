-- MySQL Workbench Forward Engineering

SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0;
SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0;
SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';

-- -----------------------------------------------------
-- Schema sistemaOcorrencias
-- -----------------------------------------------------
CREATE SCHEMA IF NOT EXISTS `sistemaOcorrencias` DEFAULT CHARACTER SET utf8mb4 ;
USE `sistemaOcorrencias` ;

-- -----------------------------------------------------
-- Table `sistemaOcorrencias`.`Usuario`
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS `sistemaOcorrencias`.`Usuario` (
  `CPF` VARCHAR(14) NOT NULL,
  `nome` VARCHAR(45) NOT NULL,
  `email` VARCHAR(45) NOT NULL,
  `senha` VARCHAR(6) NOT NULL,
  `tipo` ENUM("admin", "user") NULL,
  PRIMARY KEY (`CPF`))
ENGINE = InnoDB;


-- -----------------------------------------------------
-- Table `sistemaOcorrencias`.`Local`
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS `sistemaOcorrencias`.`Local` (
  `codigo` INT NOT NULL AUTO_INCREMENT,
  `endereco` VARCHAR(255) NULL,
  `latitude` DECIMAL(10,8) NULL,
  `longitude` DECIMAL(11,8) NULL,
  `imagem` LONGBLOB NULL,
  PRIMARY KEY (`codigo`))
ENGINE = InnoDB;


-- -----------------------------------------------------
-- Table `sistemaOcorrencias`.`tipoOcorrencia`
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS `sistemaOcorrencias`.`tipoOcorrencia` (
  `idtipoOcorrencia` INT NOT NULL AUTO_INCREMENT,
  `nome` VARCHAR(45) NULL,
  `descricao` VARCHAR(255) NULL,
  `Local_codigo` INT NULL,
  PRIMARY KEY (`idtipoOcorrencia`),
  INDEX `fk_tipoOcorrencia_Local1_idx` (`Local_codigo` ASC) VISIBLE,
  CONSTRAINT `fk_tipoOcorrencia_Local1`
    FOREIGN KEY (`Local_codigo`)
    REFERENCES `sistemaOcorrencias`.`Local` (`codigo`)
    ON DELETE NO ACTION
    ON UPDATE NO ACTION)
ENGINE = InnoDB;


-- -----------------------------------------------------
-- Table `sistemaOcorrencias`.`Ocorrencia`
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS `sistemaOcorrencias`.`Ocorrencia` (
  `idOcorrencia` INT NOT NULL AUTO_INCREMENT,
  `tipo` VARCHAR(45) NULL,
  `descricao` VARCHAR(255) NULL,
  `data` DATE NULL,
  `hora` DATETIME NULL,
  `status` VARCHAR(45) NULL,
  `Usuario_CPF` VARCHAR(14) NOT NULL,
  `Local_codigo` INT NOT NULL,
  `tipoOcorrencia_idtipoOcorrencia` INT NOT NULL,
  PRIMARY KEY (`idOcorrencia`, `tipoOcorrencia_idtipoOcorrencia`),
  UNIQUE INDEX `idOcorrencia_UNIQUE` (`idOcorrencia` ASC) VISIBLE,
  INDEX `fk_Ocorrencia_Usuario_idx` (`Usuario_CPF` ASC) VISIBLE,
  INDEX `fk_Ocorrencia_Local1_idx` (`Local_codigo` ASC) VISIBLE,
  INDEX `fk_Ocorrencia_tipoOcorrencia1_idx` (`tipoOcorrencia_idtipoOcorrencia` ASC) VISIBLE,
  CONSTRAINT `fk_Ocorrencia_Usuario`
    FOREIGN KEY (`Usuario_CPF`)
    REFERENCES `sistemaOcorrencias`.`Usuario` (`CPF`)
    ON DELETE NO ACTION
    ON UPDATE NO ACTION,
  CONSTRAINT `fk_Ocorrencia_Local1`
    FOREIGN KEY (`Local_codigo`)
    REFERENCES `sistemaOcorrencias`.`Local` (`codigo`)
    ON DELETE NO ACTION
    ON UPDATE NO ACTION,
  CONSTRAINT `fk_Ocorrencia_tipoOcorrencia1`
    FOREIGN KEY (`tipoOcorrencia_idtipoOcorrencia`)
    REFERENCES `sistemaOcorrencias`.`tipoOcorrencia` (`idtipoOcorrencia`)
    ON DELETE NO ACTION
    ON UPDATE NO ACTION)
ENGINE = InnoDB;

-- -----------------------------------------------------
-- Table `sistemaOcorrencias`.`alerta`
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS `sistemaOcorrencias`.`alerta` (
  `idalerta` INT NOT NULL AUTO_INCREMENT,
  `mensagem` VARCHAR(45) NULL,
  `dataHora` DATETIME NULL,
  `lida` ENUM("sim", "nao") NULL,
  `tipoOcorrencia_idtipoOcorrencia` INT NOT NULL,
  `Ocorrencia_idOcorrencia` INT NOT NULL,
  PRIMARY KEY (`idalerta`),
  INDEX `fk_alerta_tipoOcorrencia1_idx` (`tipoOcorrencia_idtipoOcorrencia` ASC) VISIBLE,
  INDEX `fk_alerta_Ocorrencia1_idx` (`Ocorrencia_idOcorrencia` ASC) VISIBLE,
  CONSTRAINT `fk_alerta_tipoOcorrencia1`
    FOREIGN KEY (`tipoOcorrencia_idtipoOcorrencia`)
    REFERENCES `sistemaOcorrencias`.`tipoOcorrencia` (`idtipoOcorrencia`)
    ON DELETE NO ACTION
    ON UPDATE NO ACTION,
  CONSTRAINT `fk_alerta_Ocorrencia1`
    FOREIGN KEY (`Ocorrencia_idOcorrencia`)
    REFERENCES `sistemaOcorrencias`.`Ocorrencia` (`idOcorrencia`)
    ON DELETE NO ACTION
    ON UPDATE NO ACTION)
ENGINE = InnoDB;


-- -----------------------------------------------------
-- Table `sistemaOcorrencias`.`Notificação`
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS `sistemaOcorrencias`.`Notificação` (
  `idNotificação` INT NOT NULL AUTO_INCREMENT,
  `mensagem` VARCHAR(45) NULL,
  `dataHora` DATETIME NULL,
  `lida` ENUM("sim", "nao") NULL,
  `Usuario_CPF` VARCHAR(14) NOT NULL,
  PRIMARY KEY (`idNotificação`),
  INDEX `fk_Notificação_Usuario1_idx` (`Usuario_CPF` ASC) VISIBLE,
  CONSTRAINT `fk_Notificação_Usuario1`
    FOREIGN KEY (`Usuario_CPF`)
    REFERENCES `sistemaOcorrencias`.`Usuario` (`CPF`)
    ON DELETE NO ACTION
    ON UPDATE NO ACTION)
ENGINE = InnoDB;


-- -----------------------------------------------------
-- Table `sistemaOcorrencias`.`pesquisa`
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS `sistemaOcorrencias`.`pesquisa` (
  `idpesquisa` INT NOT NULL AUTO_INCREMENT,
  `termoPesquisado` VARCHAR(45) NULL,
  `regiaoConsultada` VARCHAR(45) NULL,
  `dataHora` DATETIME NULL,
  `alerta_idalerta` INT NULL,
  `Notificação_idNotificação` INT NULL,
  PRIMARY KEY (`idpesquisa`),
  INDEX `fk_pesquisa_alerta1_idx` (`alerta_idalerta` ASC) VISIBLE,
  INDEX `fk_pesquisa_Notificação1_idx` (`Notificação_idNotificação` ASC) VISIBLE,
  CONSTRAINT `fk_pesquisa_alerta1`
    FOREIGN KEY (`alerta_idalerta`)
    REFERENCES `sistemaOcorrencias`.`alerta` (`idalerta`)
    ON DELETE NO ACTION
    ON UPDATE NO ACTION,
  CONSTRAINT `fk_pesquisa_Notificação1`
    FOREIGN KEY (`Notificação_idNotificação`)
    REFERENCES `sistemaOcorrencias`.`Notificação` (`idNotificação`)
    ON DELETE NO ACTION
    ON UPDATE NO ACTION)
ENGINE = InnoDB;


-- -----------------------------------------------------
-- Table `sistemaOcorrencias`.`Acompanhamento`
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS `sistemaOcorrencias`.`Acompanhamento` (
  `idAcompanhamento` INT NOT NULL AUTO_INCREMENT,
  `dataInicio` DATE NULL,
  `Usuario_CPF` VARCHAR(14) NOT NULL,
  PRIMARY KEY (`idAcompanhamento`, `Usuario_CPF`),
  INDEX `fk_Acompanhamento_Usuario1_idx` (`Usuario_CPF` ASC) VISIBLE,
  CONSTRAINT `fk_Acompanhamento_Usuario1`
    FOREIGN KEY (`Usuario_CPF`)
    REFERENCES `sistemaOcorrencias`.`Usuario` (`CPF`)
    ON DELETE NO ACTION
    ON UPDATE NO ACTION)
ENGINE = InnoDB;


-- -----------------------------------------------------
-- Table `sistemaOcorrencias`.`AlertaRegiao`
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS `sistemaOcorrencias`.`AlertaRegiao` (
  `idAlertaRegiao` INT NOT NULL AUTO_INCREMENT,
  `latitudeCentro` DECIMAL(10,8) NULL,
  `longitudeCentro` DECIMAL(11,8) NULL,
  `raioKM` INT NULL,
  `Usuario_CPF` VARCHAR(14) NOT NULL,
  PRIMARY KEY (`idAlertaRegiao`),
  INDEX `fk_AlertaRegiao_Usuario1_idx` (`Usuario_CPF` ASC) VISIBLE,
  CONSTRAINT `fk_AlertaRegiao_Usuario1`
    FOREIGN KEY (`Usuario_CPF`)
    REFERENCES `sistemaOcorrencias`.`Usuario` (`CPF`)
    ON DELETE NO ACTION
    ON UPDATE NO ACTION)
ENGINE = InnoDB;


-- =============================================================================
-- VIEWS (Mapa, Estatísticas e Relatório Administrativo)
-- =============================================================================

-- 1. View consolidada para o Mapa e listagem de ocorrências com GPS e Autor
CREATE OR REPLACE VIEW `vw_ocorrencias_mapa` AS
SELECT
    o.idOcorrencia AS id,
    o.tipo,
    o.descricao,
    o.data,
    o.hora,
    o.status,
    o.Usuario_CPF AS usuario_cpf,
    u.nome AS usuario_nome,
    l.codigo AS local_codigo,
    l.endereco,
    l.latitude,
    l.longitude,
    t.idtipoOcorrencia AS tipo_ocorrencia_id,
    t.nome AS categoria_nome
FROM `Ocorrencia` o
INNER JOIN `Local` l ON o.Local_codigo = l.codigo
INNER JOIN `Usuario` u ON o.Usuario_CPF = u.CPF
INNER JOIN `tipoOcorrencia` t
    ON o.tipoOcorrencia_idtipoOcorrencia = t.idtipoOcorrencia;

-- 2. View de Estatísticas por Região e Categoria (requisito de evolução e contagem)
CREATE OR REPLACE VIEW `vw_estatisticas_regiao` AS
SELECT
    COALESCE(l.endereco, 'Regiao nao informada') AS regiao,
    o.tipo AS tipo_ocorrencia,
    o.status,
    COUNT(o.idOcorrencia) AS total_ocorrencias,
    MIN(o.data) AS primeira_ocorrencia,
    MAX(o.data) AS ultima_ocorrencia
FROM `Ocorrencia` o
LEFT JOIN `Local` l ON o.Local_codigo = l.codigo
GROUP BY l.endereco, o.tipo, o.status;

-- 3. View de Relatório Geral para o Administrador (uso, pesquisas e ocorrências)
CREATE OR REPLACE VIEW `vw_relatorio_administrativo` AS
SELECT
    (SELECT COUNT(*) FROM `Usuario`) AS total_usuarios,
    (SELECT COUNT(*) FROM `Ocorrencia`) AS total_ocorrencias,
    (SELECT COUNT(*) FROM `Ocorrencia` WHERE status = 'aberta') AS ocorrencias_abertas,
    (SELECT COUNT(*) FROM `Ocorrencia` WHERE status = 'resolvida') AS ocorrencias_resolvidas,
    (SELECT COUNT(*) FROM `pesquisa`) AS total_pesquisas_realizadas,
    (SELECT COUNT(*) FROM `Acompanhamento`) AS total_acompanhamentos_ativos;


-- =============================================================================
-- TRIGGERS (Automação de Alertas e Notificações)
-- =============================================================================

DELIMITER $$

-- 1. Trigger: Ao inserir uma nova Ocorrencia, gera um Alerta automaticamente
DROP TRIGGER IF EXISTS `trg_after_insert_ocorrencia_alerta`$$
CREATE TRIGGER `trg_after_insert_ocorrencia_alerta`
AFTER INSERT ON `Ocorrencia`
FOR EACH ROW
BEGIN
    INSERT INTO `alerta` (
        mensagem,
        dataHora,
        lida,
        tipoOcorrencia_idtipoOcorrencia,
        Ocorrencia_idOcorrencia
    )
    VALUES (
        LEFT(CONCAT('Nova ocorrencia: ', COALESCE(NEW.tipo, 'Geral')), 45),
        COALESCE(NEW.hora, NOW()),
        'nao',
        NEW.tipoOcorrencia_idtipoOcorrencia,
        NEW.idOcorrencia
    );
END$$

-- 2. Trigger: Ao atualizar o status de uma Ocorrencia, notifica o autor e seguidores
DROP TRIGGER IF EXISTS `trg_after_update_ocorrencia_notificacao`$$
CREATE TRIGGER `trg_after_update_ocorrencia_notificacao`
AFTER UPDATE ON `Ocorrencia`
FOR EACH ROW
BEGIN
    IF OLD.status <> NEW.status THEN
        -- Notifica o usuário que registrou a ocorrência
        INSERT INTO `Notificação` (
            mensagem,
            dataHora,
            lida,
            Usuario_CPF
        )
        VALUES (
            LEFT(CONCAT('Ocorrencia #', NEW.idOcorrencia, ' -> ', NEW.status), 45),
            NOW(),
            'nao',
            NEW.Usuario_CPF
        );

        -- Notifica todos os usuários que estão acompanhando ocorrências no sistema
        INSERT INTO `Notificação` (
            mensagem,
            dataHora,
            lida,
            Usuario_CPF
        )
        SELECT DISTINCT
            LEFT(CONCAT('Atualizacao #', NEW.idOcorrencia, ': ', NEW.status), 45),
            NOW(),
            'nao',
            a.Usuario_CPF
        FROM `Acompanhamento` a
        WHERE a.Usuario_CPF <> NEW.Usuario_CPF;
    END IF;
END$$

DELIMITER ;

SET SQL_MODE=@OLD_SQL_MODE;
SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS;
SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS;
