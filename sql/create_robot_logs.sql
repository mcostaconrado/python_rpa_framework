-- Tabela de logs dos robôs (equivalente aos logs de Job do Orchestrator).
-- Usada por rpa_core.SqlLogHandler, ativado com LOG_TO_DATABASE=true no .env.
-- Datas em UTC, como o SYSDATETIME() do Azure SQL usado em dbo.QueueItems.

CREATE TABLE dbo.RobotLogs (
    Id           BIGINT IDENTITY(1,1) NOT NULL CONSTRAINT PK_RobotLogs PRIMARY KEY,
    RunId        UNIQUEIDENTIFIER NOT NULL,   -- uma por execução (como o Job ID)
    LoggedAt     DATETIME2(3)     NOT NULL,   -- UTC
    Level        VARCHAR(10)      NOT NULL,   -- DEBUG / INFO / WARNING / ERROR / CRITICAL
    ProcessName  NVARCHAR(100)    NOT NULL,   -- PROCESS_NAME do .env
    WorkerId     NVARCHAR(100)    NULL,       -- padrão: <nome do computador>-<id do processo>
    QueueId      INT              NULL,       -- dbo.QueueDefinitions.Id
    QueueItemId  BIGINT           NULL,       -- dbo.QueueItems.Id (preenchido durante o PROCESS)
    Reference    NVARCHAR(200)    NULL,
    Logger       NVARCHAR(200)    NULL,       -- módulo que gerou o log (ex.: framework.process)
    Message      NVARCHAR(MAX)    NOT NULL,
    Exception    NVARCHAR(MAX)    NULL        -- stack trace completo, quando houver
);

CREATE INDEX IX_RobotLogs_LoggedAt    ON dbo.RobotLogs (LoggedAt);
CREATE INDEX IX_RobotLogs_RunId       ON dbo.RobotLogs (RunId);
CREATE INDEX IX_RobotLogs_QueueItemId ON dbo.RobotLogs (QueueItemId) WHERE QueueItemId IS NOT NULL;
CREATE INDEX IX_RobotLogs_Process     ON dbo.RobotLogs (ProcessName, LoggedAt);

-- Consultas úteis:
-- Logs da última execução de um robô:
--   SELECT * FROM dbo.RobotLogs
--   WHERE RunId = (SELECT TOP 1 RunId FROM dbo.RobotLogs WHERE ProcessName = 'Meu_Robo' ORDER BY Id DESC)
--   ORDER BY Id;
-- Tudo o que aconteceu com um item da fila:
--   SELECT * FROM dbo.RobotLogs WHERE QueueItemId = 123 ORDER BY Id;
