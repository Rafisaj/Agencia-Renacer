-- ==========================================
-- BASE DE DATOS: Agencia Renacer
-- Motor: SQL Server
-- Proyecto: Algoritmización y Estructura de Datos (UNI)
--
-- Este script es IDEMPOTENTE: se puede ejecutar las veces que sea necesario.
--   * En una PC nueva crea la base de datos completa.
--   * En una base existente solo agrega lo que falte (tablas, columnas,
--     restricciones e índices) sin borrar datos.
-- ==========================================

-- 1. Crear y usar la base de datos
IF NOT EXISTS (SELECT * FROM sys.databases WHERE name = 'AgenciaRenacer')
BEGIN
    CREATE DATABASE AgenciaRenacer;
END
GO
USE AgenciaRenacer;
GO

-- ==========================================
-- MÓDULO 1: SEGURIDAD, ROLES Y EMPRESA
-- ==========================================
IF OBJECT_ID('dbo.Rol', 'U') IS NULL
CREATE TABLE Rol (
    id_rol INT IDENTITY(1,1) PRIMARY KEY,
    nombre_rol NVARCHAR(50) NOT NULL UNIQUE, -- Ej: Admin, Bodeguero, Chofer, Vendedor
    descripcion NVARCHAR(200)
);
GO

IF OBJECT_ID('dbo.Usuario', 'U') IS NULL
CREATE TABLE Usuario (
    id_usuario INT IDENTITY(1,1) PRIMARY KEY,
    id_rol INT NOT NULL,
    nombre_completo NVARCHAR(100) NOT NULL,
    nombre_usuario NVARCHAR(50) NOT NULL UNIQUE,
    password_hash NVARCHAR(255) NOT NULL,
    estado BIT DEFAULT 1, -- 1: Activo, 0: Inactivo
    fecha_creacion DATETIME DEFAULT GETDATE(),
    CONSTRAINT FK_Usuario_Rol FOREIGN KEY (id_rol) REFERENCES Rol(id_rol)
);
GO

IF OBJECT_ID('dbo.Configuracion_Empresa', 'U') IS NULL
CREATE TABLE Configuracion_Empresa (
    id_config INT IDENTITY(1,1) PRIMARY KEY,
    razon_social NVARCHAR(150) NOT NULL,
    nombre_comercial NVARCHAR(150) NOT NULL,
    ruc NVARCHAR(20) NOT NULL UNIQUE,          -- RUC DGI Nicaragua
    direccion_matriz NVARCHAR(255),
    telefono NVARCHAR(20),
    email NVARCHAR(100),
    actividad_economica NVARCHAR(255),
    logo_path NVARCHAR(255),
    serie_factura NVARCHAR(10) DEFAULT 'B-001', -- Formato de factura: B-001-00001
    correlativo_actual INT DEFAULT 0,
    fecha_inicio_actividades DATE
);
GO

-- ==========================================
-- MÓDULO 2: CATÁLOGO Y MAESTROS
-- ==========================================
IF OBJECT_ID('dbo.Categoria', 'U') IS NULL
CREATE TABLE Categoria (
    id_categoria INT IDENTITY(1,1) PRIMARY KEY,
    nombre NVARCHAR(50) NOT NULL UNIQUE -- Ej: Gaseosa, Envase Retornable, Cajilla
);
GO

IF OBJECT_ID('dbo.Producto', 'U') IS NULL
CREATE TABLE Producto (
    id_producto INT IDENTITY(1,1) PRIMARY KEY,
    id_categoria INT NOT NULL,
    codigo NVARCHAR(50) NOT NULL UNIQUE,
    nombre NVARCHAR(100) NOT NULL,
    descripcion NVARCHAR(255),
    precio_venta DECIMAL(10,2) NOT NULL,
    precio_costo DECIMAL(10,2) NOT NULL,
    valor_garantia_envase DECIMAL(10,2) DEFAULT 0, -- Valor si no devuelven el envase
    stock_bodega INT DEFAULT 0,
    estado BIT DEFAULT 1,
    CONSTRAINT FK_Producto_Categoria FOREIGN KEY (id_categoria) REFERENCES Categoria(id_categoria)
);
GO

IF OBJECT_ID('dbo.Cliente', 'U') IS NULL
CREATE TABLE Cliente (
    id_cliente INT IDENTITY(1,1) PRIMARY KEY,
    nombre_comercial NVARCHAR(100) NOT NULL,
    nombre_contacto NVARCHAR(100),
    ruc_cedula NVARCHAR(20) UNIQUE, -- RUC o Cédula
    telefono NVARCHAR(20),
    direccion NVARCHAR(255),
    saldo_dinero DECIMAL(10,2) DEFAULT 0,
    saldo_envases INT DEFAULT 0,
    limite_credito_dinero DECIMAL(10,2) DEFAULT 0,
    limite_credito_envases INT DEFAULT 0,
    estado BIT DEFAULT 1,
    fecha_registro DATETIME DEFAULT GETDATE()
);
GO

-- ==========================================
-- MÓDULO 3: LOGÍSTICA Y VEHÍCULOS
-- ==========================================
IF OBJECT_ID('dbo.Vehiculo', 'U') IS NULL
CREATE TABLE Vehiculo (
    id_vehiculo INT IDENTITY(1,1) PRIMARY KEY,
    placa NVARCHAR(20) NOT NULL UNIQUE,
    marca NVARCHAR(50),
    modelo NVARCHAR(50),
    capacidad_cajas INT DEFAULT 0, -- Capacidad máxima de cajas que transporta
    estado NVARCHAR(20) DEFAULT 'DISPONIBLE' -- DISPONIBLE, EN_RUTA, TALLER
);
GO

-- ==========================================
-- MÓDULO 4: NÚCLEO DEL NEGOCIO (TRANSACCIONES)
-- ==========================================
IF OBJECT_ID('dbo.Movimiento', 'U') IS NULL
CREATE TABLE Movimiento (
    id_movimiento INT IDENTITY(1,1) PRIMARY KEY,
    fecha_hora DATETIME DEFAULT GETDATE(),
    id_cliente INT NOT NULL,
    id_usuario INT NOT NULL,
    id_vehiculo INT NULL, -- El vehículo que hizo la ruta (puede ser nulo si es venta en bodega)
    tipo_movimiento NVARCHAR(20) NOT NULL, -- 'VENTA', 'RECOLECCION', 'COMPRA', 'AJUSTE'
    estado NVARCHAR(20) NOT NULL CONSTRAINT DF_Movimiento_Estado DEFAULT 'COMPLETADO',
    observacion NVARCHAR(255),
    CONSTRAINT FK_Movimiento_Cliente FOREIGN KEY (id_cliente) REFERENCES Cliente(id_cliente),
    CONSTRAINT FK_Movimiento_Usuario FOREIGN KEY (id_usuario) REFERENCES Usuario(id_usuario),
    CONSTRAINT FK_Movimiento_Vehiculo FOREIGN KEY (id_vehiculo) REFERENCES Vehiculo(id_vehiculo),
    CONSTRAINT CHK_TipoMov CHECK (tipo_movimiento IN ('VENTA', 'RECOLECCION', 'COMPRA', 'AJUSTE')),
    CONSTRAINT CHK_EstadoMov CHECK (estado IN ('COMPLETADO', 'PENDIENTE', 'ANULADO'))
);
GO

IF OBJECT_ID('dbo.Detalle_Movimiento', 'U') IS NULL
CREATE TABLE Detalle_Movimiento (
    id_detalle INT IDENTITY(1,1) PRIMARY KEY,
    id_movimiento INT NOT NULL,
    id_producto INT NOT NULL,
    cantidad INT NOT NULL,
    tipo_operacion NVARCHAR(20) NOT NULL, -- 'ENTREGA' (sale) o 'RECOLECCION' (entra)
    precio_unitario DECIMAL(10,2) NOT NULL,
    subtotal DECIMAL(10,2) NOT NULL,
    CONSTRAINT FK_Detalle_Movimiento FOREIGN KEY (id_movimiento) REFERENCES Movimiento(id_movimiento),
    CONSTRAINT FK_Detalle_Producto FOREIGN KEY (id_producto) REFERENCES Producto(id_producto),
    CONSTRAINT CHK_TipoOperacion CHECK (tipo_operacion IN ('ENTREGA', 'RECOLECCION')),
    CONSTRAINT CHK_Detalle_Cantidad CHECK (cantidad > 0),
    CONSTRAINT CHK_Detalle_Precio CHECK (precio_unitario >= 0 AND subtotal >= 0)
);
GO

-- ==========================================
-- MÓDULO 5: CONTROL DE INVENTARIO (KARDEX)
-- ==========================================
IF OBJECT_ID('dbo.Kardex', 'U') IS NULL
CREATE TABLE Kardex (
    id_kardex INT IDENTITY(1,1) PRIMARY KEY,
    fecha_hora DATETIME DEFAULT GETDATE(),
    id_producto INT NOT NULL,
    tipo_movimiento NVARCHAR(20) NOT NULL, -- 'ENTRADA', 'SALIDA'
    cantidad INT NOT NULL,
    stock_resultante INT NOT NULL,
    id_movimiento_referencia INT NULL,
    id_usuario INT NOT NULL,
    motivo NVARCHAR(100),
    CONSTRAINT FK_Kardex_Producto FOREIGN KEY (id_producto) REFERENCES Producto(id_producto),
    CONSTRAINT FK_Kardex_Usuario FOREIGN KEY (id_usuario) REFERENCES Usuario(id_usuario),
    CONSTRAINT FK_Kardex_Movimiento FOREIGN KEY (id_movimiento_referencia) REFERENCES Movimiento(id_movimiento)
);
GO

-- ==========================================
-- MÓDULO 6: FACTURACIÓN Y FISCAL (DGI)
-- ==========================================
IF OBJECT_ID('dbo.Factura', 'U') IS NULL
CREATE TABLE Factura (
    id_factura INT IDENTITY(1,1) PRIMARY KEY,
    id_movimiento INT NOT NULL UNIQUE,           -- Relación 1 a 1 con Movimiento de tipo VENTA
    numero_factura NVARCHAR(50) NOT NULL UNIQUE, -- Ej: B-001-00045
    fecha_emision DATETIME DEFAULT GETDATE(),

    subtotal DECIMAL(10,2) NOT NULL,
    iva_porcentaje DECIMAL(5,2) DEFAULT 15.00,
    iva_monto DECIMAL(10,2) NOT NULL,
    total DECIMAL(10,2) NOT NULL,

    metodo_pago NVARCHAR(50),
    estado NVARCHAR(20) DEFAULT 'EMITIDA',
    observaciones NVARCHAR(255),

    CONSTRAINT FK_Factura_Movimiento FOREIGN KEY (id_movimiento) REFERENCES Movimiento(id_movimiento),
    CONSTRAINT CHK_EstadoFactura CHECK (estado IN ('EMITIDA', 'ANULADA', 'PAGADA')),
    CONSTRAINT CHK_Factura_Montos CHECK (subtotal >= 0 AND iva_monto >= 0 AND total >= 0)
);
GO

-- ==========================================
-- MÓDULO 7: CRÉDITO - ABONOS DE CLIENTES
-- ==========================================
IF OBJECT_ID('dbo.Pago_Cliente', 'U') IS NULL
CREATE TABLE Pago_Cliente (
    id_pago INT IDENTITY(1,1) PRIMARY KEY,
    id_cliente INT NOT NULL,
    id_usuario INT NOT NULL,                 -- Quién registró el abono
    fecha_hora DATETIME NOT NULL DEFAULT GETDATE(),
    monto DECIMAL(10,2) NOT NULL,
    metodo_pago NVARCHAR(30) NOT NULL DEFAULT 'Efectivo',
    observacion NVARCHAR(255) NULL,
    CONSTRAINT FK_Pago_Cliente FOREIGN KEY (id_cliente) REFERENCES Cliente(id_cliente),
    CONSTRAINT FK_Pago_Usuario FOREIGN KEY (id_usuario) REFERENCES Usuario(id_usuario),
    CONSTRAINT CHK_Pago_Monto CHECK (monto > 0)
);
GO

-- ==========================================
-- MÓDULO 8: RUTAS DEL CHOFER (única definición; fase7 ya no la cambia)
-- ==========================================
IF OBJECT_ID('dbo.Ruta_Diaria', 'U') IS NULL
CREATE TABLE Ruta_Diaria (
    id_ruta INT IDENTITY(1,1) PRIMARY KEY,
    id_chofer INT NOT NULL,
    id_vehiculo INT NOT NULL,
    fecha DATE NOT NULL,
    hora_inicio TIME NULL,
    hora_cierre TIME NULL,
    estado NVARCHAR(20) NOT NULL DEFAULT 'ACTIVA', -- ACTIVA, CERRADA
    total_entregas INT NOT NULL DEFAULT 0,
    total_recaudado DECIMAL(10,2) NOT NULL DEFAULT 0,
    total_envases_recogidos INT NOT NULL DEFAULT 0,
    observaciones NVARCHAR(255) NULL,
    CONSTRAINT FK_Ruta_Chofer FOREIGN KEY (id_chofer) REFERENCES Usuario(id_usuario),
    CONSTRAINT FK_Ruta_Vehiculo FOREIGN KEY (id_vehiculo) REFERENCES Vehiculo(id_vehiculo),
    CONSTRAINT CHK_EstadoRuta CHECK (estado IN ('ACTIVA', 'CERRADA'))
);
GO

IF OBJECT_ID('dbo.Detalle_Ruta', 'U') IS NULL
CREATE TABLE Detalle_Ruta (
    id_detalle_ruta INT IDENTITY(1,1) PRIMARY KEY,
    id_ruta INT NOT NULL,
    id_movimiento INT NOT NULL, -- Vincula con el movimiento de venta
    id_cliente INT NOT NULL,
    fecha_hora DATETIME NOT NULL DEFAULT GETDATE(),
    monto_cobrado DECIMAL(10,2) NOT NULL DEFAULT 0,
    CONSTRAINT FK_DetalleRuta_Ruta FOREIGN KEY (id_ruta) REFERENCES Ruta_Diaria(id_ruta),
    CONSTRAINT FK_DetalleRuta_Movimiento FOREIGN KEY (id_movimiento) REFERENCES Movimiento(id_movimiento),
    CONSTRAINT FK_DetalleRuta_Cliente FOREIGN KEY (id_cliente) REFERENCES Cliente(id_cliente)
);
GO

-- ==========================================
-- AJUSTES PARA BASES CREADAS CON LA VERSIÓN ANTERIOR DEL SCRIPT
-- (en una base nueva estos bloques no hacen nada)
-- ==========================================

-- Ruta_Diaria creada por fase7 no tenía la columna observaciones
IF COL_LENGTH('dbo.Ruta_Diaria', 'observaciones') IS NULL
    ALTER TABLE Ruta_Diaria ADD observaciones NVARCHAR(255) NULL;
GO

-- Movimiento.estado: valor por defecto 'COMPLETADO' (antes 'PROCESADO') y CHECK de estados
UPDATE Movimiento SET estado = 'COMPLETADO' WHERE estado IS NULL OR estado = 'PROCESADO';
GO
DECLARE @df SYSNAME = (
    SELECT dc.name FROM sys.default_constraints dc
    JOIN sys.columns c ON c.object_id = dc.parent_object_id AND c.column_id = dc.parent_column_id
    WHERE dc.parent_object_id = OBJECT_ID('dbo.Movimiento') AND c.name = 'estado');
IF @df IS NOT NULL AND @df <> 'DF_Movimiento_Estado'
BEGIN
    EXEC('ALTER TABLE Movimiento DROP CONSTRAINT [' + @df + ']');
    SET @df = NULL;
END
IF @df IS NULL
    ALTER TABLE Movimiento ADD CONSTRAINT DF_Movimiento_Estado DEFAULT 'COMPLETADO' FOR estado;
GO
IF OBJECT_ID('dbo.CHK_EstadoMov', 'C') IS NULL
    ALTER TABLE Movimiento ADD CONSTRAINT CHK_EstadoMov CHECK (estado IN ('COMPLETADO', 'PENDIENTE', 'ANULADO'));
GO

-- Restricciones de valores no negativos
IF OBJECT_ID('dbo.CHK_Detalle_Cantidad', 'C') IS NULL
    ALTER TABLE Detalle_Movimiento ADD CONSTRAINT CHK_Detalle_Cantidad CHECK (cantidad > 0);
IF OBJECT_ID('dbo.CHK_Detalle_Precio', 'C') IS NULL
    ALTER TABLE Detalle_Movimiento ADD CONSTRAINT CHK_Detalle_Precio CHECK (precio_unitario >= 0 AND subtotal >= 0);
IF OBJECT_ID('dbo.CHK_Factura_Montos', 'C') IS NULL
    ALTER TABLE Factura ADD CONSTRAINT CHK_Factura_Montos CHECK (subtotal >= 0 AND iva_monto >= 0 AND total >= 0);
GO

-- Índices duplicados que creaba la versión anterior de fase7
IF EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Ruta_Diaria_Chofer_Fecha' AND object_id = OBJECT_ID('dbo.Ruta_Diaria'))
    DROP INDEX IX_Ruta_Diaria_Chofer_Fecha ON Ruta_Diaria;
IF EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Detalle_Ruta_Ruta' AND object_id = OBJECT_ID('dbo.Detalle_Ruta'))
    DROP INDEX IX_Detalle_Ruta_Ruta ON Detalle_Ruta;
GO

-- ==========================================
-- ÍNDICES (consultas más frecuentes del sistema)
-- ==========================================
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_RutaDiaria_Chofer_Fecha')
    CREATE INDEX IX_RutaDiaria_Chofer_Fecha ON Ruta_Diaria(id_chofer, fecha, estado);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_DetalleRuta_Ruta')
    CREATE INDEX IX_DetalleRuta_Ruta ON Detalle_Ruta(id_ruta);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Movimiento_Cliente_Fecha')
    CREATE INDEX IX_Movimiento_Cliente_Fecha ON Movimiento(id_cliente, fecha_hora);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Movimiento_Fecha_Tipo')
    CREATE INDEX IX_Movimiento_Fecha_Tipo ON Movimiento(fecha_hora, tipo_movimiento);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_DetalleMov_Movimiento')
    CREATE INDEX IX_DetalleMov_Movimiento ON Detalle_Movimiento(id_movimiento);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Kardex_Producto_Fecha')
    CREATE INDEX IX_Kardex_Producto_Fecha ON Kardex(id_producto, fecha_hora);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Factura_FechaEmision')
    CREATE INDEX IX_Factura_FechaEmision ON Factura(fecha_emision);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_PagoCliente_Cliente_Fecha')
    CREATE INDEX IX_PagoCliente_Cliente_Fecha ON Pago_Cliente(id_cliente, fecha_hora);
GO

PRINT 'Base de datos AgenciaRenacer lista.';
GO
