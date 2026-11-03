-- =============================================================================
-- scripts/seed_fase3.sql - Datos de Prueba para Catálogo de Productos y Clientes
-- Sistema de Distribución y Control de Envases - Agencia Renacer
-- =============================================================================

USE AgenciaRenacer;
GO

SET NOCOUNT ON;

-- -----------------------------------------------------------------------------
-- 1. CATEGORÍAS
-- -----------------------------------------------------------------------------
PRINT 'Insertando Categorías...';

IF NOT EXISTS (SELECT 1 FROM Categoria WHERE nombre = 'Gaseosa')
    INSERT INTO Categoria (nombre) VALUES ('Gaseosa');

IF NOT EXISTS (SELECT 1 FROM Categoria WHERE nombre = 'Envase Retornable')
    INSERT INTO Categoria (nombre) VALUES ('Envase Retornable');

IF NOT EXISTS (SELECT 1 FROM Categoria WHERE nombre = 'Cajilla')
    INSERT INTO Categoria (nombre) VALUES ('Cajilla');

GO

-- -----------------------------------------------------------------------------
-- 2. PRODUCTOS
-- -----------------------------------------------------------------------------
PRINT 'Insertando Productos de Ejemplo...';

DECLARE @id_cat_gaseosa INT = (SELECT id_categoria FROM Categoria WHERE nombre = 'Gaseosa');
DECLARE @id_cat_envase INT = (SELECT id_categoria FROM Categoria WHERE nombre = 'Envase Retornable');
DECLARE @id_cat_cajilla INT = (SELECT id_categoria FROM Categoria WHERE nombre = 'Cajilla');

-- 1. Coca-Cola Vidrio 600ml
IF NOT EXISTS (SELECT 1 FROM Producto WHERE codigo = 'CC-600VR')
    INSERT INTO Producto (
        id_categoria, codigo, nombre, descripcion,
        precio_venta, precio_costo, valor_garantia_envase,
        stock_bodega, estado
    ) VALUES (
        @id_cat_gaseosa, 'CC-600VR', 'Coca-Cola 600ml Vidrio Retornable',
        'Gaseosa Coca-Cola en botella de vidrio retornable de 600ml',
        25.00, 18.50, 10.00, 120, 1
    );

-- 2. Fanta Naranja Vidrio 600ml
IF NOT EXISTS (SELECT 1 FROM Producto WHERE codigo = 'FN-600VR')
    INSERT INTO Producto (
        id_categoria, codigo, nombre, descripcion,
        precio_venta, precio_costo, valor_garantia_envase,
        stock_bodega, estado
    ) VALUES (
        @id_cat_gaseosa, 'FN-600VR', 'Fanta Naranja 600ml Vidrio Retornable',
        'Gaseosa sabor naranja en botella de vidrio retornable de 600ml',
        23.00, 17.00, 10.00, 80, 1
    );

-- 3. Sprite Vidrio 600ml (Stock crítico para probar alertas)
IF NOT EXISTS (SELECT 1 FROM Producto WHERE codigo = 'SP-600VR')
    INSERT INTO Producto (
        id_categoria, codigo, nombre, descripcion,
        precio_venta, precio_costo, valor_garantia_envase,
        stock_bodega, estado
    ) VALUES (
        @id_cat_gaseosa, 'SP-600VR', 'Sprite 600ml Vidrio Retornable',
        'Gaseosa lima-limón en botella retornable 600ml (Stock Crítico)',
        23.00, 17.00, 10.00, 4, 1
    );

-- 4. Envase Vacío Vidrio 600ml (Activo para recolección)
IF NOT EXISTS (SELECT 1 FROM Producto WHERE codigo = 'ENV-600V')
    INSERT INTO Producto (
        id_categoria, codigo, nombre, descripcion,
        precio_venta, precio_costo, valor_garantia_envase,
        stock_bodega, estado
    ) VALUES (
        @id_cat_envase, 'ENV-600V', 'Envase Vacío Vidrio 600ml',
        'Botella de vidrio vacía para reposición o depósito de garantía',
        10.00, 8.00, 10.00, 250, 1
    );

-- 5. Cajilla Plástica 24 Unidades
IF NOT EXISTS (SELECT 1 FROM Producto WHERE codigo = 'CAJ-24P')
    INSERT INTO Producto (
        id_categoria, codigo, nombre, descripcion,
        precio_venta, precio_costo, valor_garantia_envase,
        stock_bodega, estado
    ) VALUES (
        @id_cat_cajilla, 'CAJ-24P', 'Cajilla Plástica 24 Botellas',
        'Cajilla plástica porta envases de 24 botellas de 600ml',
        120.00, 95.00, 120.00, 45, 1
    );

GO

-- -----------------------------------------------------------------------------
-- 3. CLIENTES DE PRUEBA
-- -----------------------------------------------------------------------------
PRINT 'Insertando Clientes con Diversos Saldos...';

-- 1. Pulpería La Bendición (Buen cliente, saldo de envases bajo)
IF NOT EXISTS (SELECT 1 FROM Cliente WHERE ruc_cedula = 'J0310000001001')
    INSERT INTO Cliente (
        nombre_comercial, nombre_contacto, ruc_cedula,
        telefono, direccion, saldo_dinero, saldo_envases,
        limite_credito_dinero, limite_credito_envases, estado, fecha_registro
    ) VALUES (
        'Pulpería La Bendición', 'Doña María López', 'J0310000001001',
        '+505 8823-1100', 'Barrio Monseñor Lezcano, de la iglesia 2c al lago',
        0.00, 6, 2500.00, 24, 1, GETDATE()
    );

-- 2. Mini Super El Ahorro (Saldo de envases medio)
IF NOT EXISTS (SELECT 1 FROM Cliente WHERE ruc_cedula = 'J0310000002002')
    INSERT INTO Cliente (
        nombre_comercial, nombre_contacto, ruc_cedula,
        telefono, direccion, saldo_dinero, saldo_envases,
        limite_credito_dinero, limite_credito_envases, estado, fecha_registro
    ) VALUES (
        'Mini Super El Ahorro', 'Carlos Mendoza', 'J0310000002002',
        '+505 8945-2233', 'Colonia Centroamérica, del colegio 1c abajo',
        450.00, 16, 5000.00, 48, 1, GETDATE()
    );

-- 3. Pulpería Don Chepe (Alto saldo de envases adeudados - Alerta Roja)
IF NOT EXISTS (SELECT 1 FROM Cliente WHERE ruc_cedula = '001-150880-0023K')
    INSERT INTO Cliente (
        nombre_comercial, nombre_contacto, ruc_cedula,
        telefono, direccion, saldo_dinero, saldo_envases,
        limite_credito_dinero, limite_credito_envases, estado, fecha_registro
    ) VALUES (
        'Pulpería Don Chepe', 'José Martínez', '001-150880-0023K',
        '+505 8611-7788', 'Barrio San Judas, del ceibo 3c al sur',
        1250.00, 32, 2000.00, 24, 1, GETDATE()
    );

-- 4. Abarrotería La Central (Cliente nuevo sin deudas)
IF NOT EXISTS (SELECT 1 FROM Cliente WHERE ruc_cedula = 'J0310000004004')
    INSERT INTO Cliente (
        nombre_comercial, nombre_contacto, ruc_cedula,
        telefono, direccion, saldo_dinero, saldo_envases,
        limite_credito_dinero, limite_credito_envases, estado, fecha_registro
    ) VALUES (
        'Abarrotería La Central', 'Rosa González', 'J0310000004004',
        '+505 8734-9911', 'Mercado Oriental, Galillo 4 tramo 128',
        0.00, 0, 8000.00, 96, 1, GETDATE()
    );

-- 5. Comedor y Pupusería Doña Rosa (Saldo mixto moderado)
IF NOT EXISTS (SELECT 1 FROM Cliente WHERE ruc_cedula = '001-200475-0011L')
    INSERT INTO Cliente (
        nombre_comercial, nombre_contacto, ruc_cedula,
        telefono, direccion, saldo_dinero, saldo_envases,
        limite_credito_dinero, limite_credito_envases, estado, fecha_registro
    ) VALUES (
        'Comedor Doña Rosa', 'Rosaura Castillo', '001-200475-0011L',
        '+505 8422-3344', 'Reparto Schick, de la terminal 1c al este',
        320.00, 10, 1500.00, 20, 1, GETDATE()
    );

GO

PRINT 'Datos de prueba insertados con éxito.';
