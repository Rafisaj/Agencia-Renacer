-- =============================================================================
-- FASE 7: Módulo del Chofer - Tablas de Control de Rutas
-- Base de Datos: AgenciaRenacer
-- Motor: SQL Server (T-SQL)
--
-- NOTA: Desde la revisión, Ruta_Diaria y Detalle_Ruta se crean en
-- SQLQueryBasedeDatos.sql. Este script usa EXACTAMENTE la misma definición
-- (mismas columnas, restricciones e índices), así que da igual cuál se
-- ejecute primero: la tabla siempre queda igual.
-- =============================================================================

USE AgenciaRenacer;
GO

IF OBJECT_ID('dbo.Ruta_Diaria', 'U') IS NULL
BEGIN
    CREATE TABLE Ruta_Diaria (
        id_ruta                 INT IDENTITY(1,1) PRIMARY KEY,
        id_chofer               INT           NOT NULL,
        id_vehiculo             INT           NOT NULL,
        fecha                   DATE          NOT NULL,
        hora_inicio             TIME          NULL,
        hora_cierre             TIME          NULL,
        estado                  NVARCHAR(20)  NOT NULL DEFAULT 'ACTIVA',
        total_entregas          INT           NOT NULL DEFAULT 0,
        total_recaudado         DECIMAL(10,2) NOT NULL DEFAULT 0,
        total_envases_recogidos INT           NOT NULL DEFAULT 0,
        observaciones           NVARCHAR(255) NULL,

        CONSTRAINT FK_Ruta_Chofer   FOREIGN KEY (id_chofer)   REFERENCES Usuario(id_usuario),
        CONSTRAINT FK_Ruta_Vehiculo FOREIGN KEY (id_vehiculo) REFERENCES Vehiculo(id_vehiculo),
        CONSTRAINT CHK_EstadoRuta   CHECK (estado IN ('ACTIVA', 'CERRADA'))
    );
    PRINT 'Tabla Ruta_Diaria creada.';
END
ELSE
    PRINT 'Tabla Ruta_Diaria ya existe.';
GO

IF COL_LENGTH('dbo.Ruta_Diaria', 'observaciones') IS NULL
    ALTER TABLE Ruta_Diaria ADD observaciones NVARCHAR(255) NULL;
GO

IF OBJECT_ID('dbo.Detalle_Ruta', 'U') IS NULL
BEGIN
    CREATE TABLE Detalle_Ruta (
        id_detalle_ruta INT IDENTITY(1,1) PRIMARY KEY,
        id_ruta         INT           NOT NULL,
        id_movimiento   INT           NOT NULL,
        id_cliente      INT           NOT NULL,
        fecha_hora      DATETIME      NOT NULL DEFAULT GETDATE(),
        monto_cobrado   DECIMAL(10,2) NOT NULL DEFAULT 0,

        CONSTRAINT FK_DetalleRuta_Ruta       FOREIGN KEY (id_ruta)       REFERENCES Ruta_Diaria(id_ruta),
        CONSTRAINT FK_DetalleRuta_Movimiento FOREIGN KEY (id_movimiento) REFERENCES Movimiento(id_movimiento),
        CONSTRAINT FK_DetalleRuta_Cliente    FOREIGN KEY (id_cliente)    REFERENCES Cliente(id_cliente)
    );
    PRINT 'Tabla Detalle_Ruta creada.';
END
ELSE
    PRINT 'Tabla Detalle_Ruta ya existe.';
GO

-- Índices (mismos nombres que en SQLQueryBasedeDatos.sql)
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_RutaDiaria_Chofer_Fecha')
    CREATE INDEX IX_RutaDiaria_Chofer_Fecha ON Ruta_Diaria (id_chofer, fecha, estado);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_DetalleRuta_Ruta')
    CREATE INDEX IX_DetalleRuta_Ruta ON Detalle_Ruta (id_ruta);
GO

PRINT 'Fase 7 - Scripts SQL ejecutados correctamente.';
GO
