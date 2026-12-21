-- Robot log table (equivalent to Orchestrator Job logs).
-- Used by rpa_core.SqlLogHandler, enabled with LOG_TO_DATABASE=true in .env.
-- Dates in UTC, like the Azure SQL SYSDATETIME() used in dbo.QueueItems.

CREATE TABLE dbo.RobotLogs (
    Id           BIGINT IDENTITY(1,1) NOT NULL CONSTRAINT PK_RobotLogs PRIMARY KEY,
    RunId        UNIQUEIDENTIFIER NOT NULL,   -- one per run (like the Job ID)
    LoggedAt     DATETIME2(3)     NOT NULL,   -- UTC
    Level        VARCHAR(10)      NOT NULL,   -- DEBUG / INFO / WARNING / ERROR / CRITICAL
    ProcessName  NVARCHAR(100)    NOT NULL,   -- PROCESS_NAME from .env
    WorkerId     NVARCHAR(100)    NULL,       -- default: <computer name>-<process id>
    QueueId      INT              NULL,       -- dbo.QueueDefinitions.Id
    QueueItemId  BIGINT           NULL,       -- dbo.QueueItems.Id (set during PROCESS)
    Reference    NVARCHAR(200)    NULL,
    Logger       NVARCHAR(200)    NULL,       -- module that wrote the log (e.g. framework.process)
    Message      NVARCHAR(MAX)    NOT NULL,
    Exception    NVARCHAR(MAX)    NULL        -- full stack trace, when there is one
);

CREATE INDEX IX_RobotLogs_LoggedAt    ON dbo.RobotLogs (LoggedAt);
CREATE INDEX IX_RobotLogs_RunId       ON dbo.RobotLogs (RunId);
CREATE INDEX IX_RobotLogs_QueueItemId ON dbo.RobotLogs (QueueItemId) WHERE QueueItemId IS NOT NULL;
CREATE INDEX IX_RobotLogs_Process     ON dbo.RobotLogs (ProcessName, LoggedAt);

-- Useful queries:
-- Logs of a robot's last run:
--   SELECT * FROM dbo.RobotLogs
--   WHERE RunId = (SELECT TOP 1 RunId FROM dbo.RobotLogs WHERE ProcessName = 'My_Robot' ORDER BY Id DESC)
--   ORDER BY Id;
-- Everything that happened to one queue item:
--   SELECT * FROM dbo.RobotLogs WHERE QueueItemId = 123 ORDER BY Id;
