-- =============================================================================
-- scripts/seed_fase4.sql - Datos de Prueba de Transacciones y Vehículos
-- Sistema de Distribución y Control de Envases - Agencia Renacer
-- =============================================================================

USE AgenciaRenacer;
GO

SET NOCOUNT ON;

-- -----------------------------------------------------------------------------
-- 1. VEHÍCULOS DE DISTRIBUCIÓN
-- -----------------------------------------------------------------------------
PRINT 'Insertando Vehículos de Distribución...';

IF NOT EXISTS (SELECT 1 FROM Vehiculo WHERE placa = 'M-234567')
    INSERT INTO Vehiculo (placa, marca, modelo, capacidad_cajas, estado)
    VALUES ('M-234567', 'Isuzu', 'Forward 500 (Camión)', 150, 'DISPONIBLE');

IF NOT EXISTS (SELECT 1 FROM Vehiculo WHERE placa = 'M-345678')
    INSERT INTO Vehiculo (placa, marca, modelo, capacidad_cajas, estado)
    VALUES ('M-345678', 'Toyota', 'Hilux Reparto Rápido', 40, 'DISPONIBLE');

GO

-- -----------------------------------------------------------------------------
-- 2. MOVIMIENTOS TRANSACCIONALES DE PRUEBA
-- -----------------------------------------------------------------------------
PRINT 'Insertando Movimientos Transaccionales de Prueba...';

DECLARE @id_usr INT = (SELECT TOP 1 id_usuario FROM Usuario WHERE nombre_usuario = 'admin');
DECLARE @id_veh INT = (SELECT TOP 1 id_vehiculo FROM Vehiculo WHERE placa = 'M-234567');
DECLARE @id_cli_1 INT = (SELECT TOP 1 id_cliente FROM Cliente WHERE ruc_cedula = 'J0310000001001'); -- Pulpería La Bendición
DECLARE @id_cli_2 INT = (SELECT TOP 1 id_cliente FROM Cliente WHERE ruc_cedula = 'J0310000002002'); -- Mini Super El Ahorro

DECLARE @id_prod_coca INT = (SELECT TOP 1 id_producto FROM Producto WHERE codigo = 'CC-600VR');
DECLARE @id_prod_envase INT = (SELECT TOP 1 id_producto FROM Producto WHERE codigo = 'ENV-600V');

-- MOVIMIENTO 1: VENTA DE 10 COCA-COLAS CON PRÉSTAMO DE ENVASES A PULPERÍA LA BENDICIÓN
IF NOT EXISTS (SELECT 1 FROM Movimiento WHERE observacion = 'Venta inicial de prueba Fase 4')
BEGIN
    DECLARE @id_mov_1 INT;
    
    INSERT INTO Movimiento (
        fecha_hora, id_cliente, id_usuario, id_vehiculo,
        tipo_movimiento, estado, observacion
    ) VALUES (
        DATEADD(hour, -3, GETDATE()), @id_cli_1, @id_usr, @id_veh,
        'VENTA', 'COMPLETADO', 'Venta inicial de prueba Fase 4'
    );
    SET @id_mov_1 = SCOPE_IDENTITY();

    -- Detalle 1: 10 Coca-Colas entregadas
    INSERT INTO Detalle_Movimiento (
        id_movimiento, id_producto, cantidad, tipo_operacion,
        precio_unitario, subtotal
    ) VALUES (
        @id_mov_1, @id_prod_coca, 10, 'ENTREGA', 25.00, 250.00
    );

    -- Descontar stock real y préstamo de envases al cliente (Coca-Cola es retornable)
    UPDATE Producto SET stock_bodega = stock_bodega - 10 WHERE id_producto = @id_prod_coca;
    UPDATE Cliente SET saldo_envases = saldo_envases + 10 WHERE id_cliente = @id_cli_1;

    -- Kardex salida producto (stock resultante calculado, no fijo)
    INSERT INTO Kardex (
        fecha_hora, id_producto, tipo_movimiento, cantidad,
        stock_resultante, id_movimiento_referencia, id_usuario, motivo
    ) VALUES (
        DATEADD(hour, -3, GETDATE()), @id_prod_coca, 'SALIDA', 10,
        (SELECT stock_bodega FROM Producto WHERE id_producto = @id_prod_coca),
        @id_mov_1, @id_usr, 'Venta y Despacho Movimiento #' + CAST(@id_mov_1 AS VARCHAR)
    );

    -- Factura Fiscal DGI
    INSERT INTO Factura (
        id_movimiento, numero_factura, fecha_emision,
        subtotal, iva_porcentaje, iva_monto, total,
        metodo_pago, estado, observaciones
    ) VALUES (
        @id_mov_1, 'B-001-00001', DATEADD(hour, -3, GETDATE()),  -- mismo formato que genera la app
        250.00, 15.00, 37.50, 287.50,
        'Efectivo', 'EMITIDA', 'Factura DGI Venta Inicial'
    );
END;

-- MOVIMIENTO 2: RECOLECCIÓN DE 8 ENVASES VACÍOS DE MINI SUPER EL AHORRO
IF NOT EXISTS (SELECT 1 FROM Movimiento WHERE observacion = 'Recolección de envases en ruta Fase 4')
BEGIN
    DECLARE @id_mov_2 INT;
    
    INSERT INTO Movimiento (
        fecha_hora, id_cliente, id_usuario, id_vehiculo,
        tipo_movimiento, estado, observacion
    ) VALUES (
        DATEADD(hour, -1, GETDATE()), @id_cli_2, @id_usr, @id_veh,
        'RECOLECCION', 'COMPLETADO', 'Recolección de envases en ruta Fase 4'
    );
    SET @id_mov_2 = SCOPE_IDENTITY();

    -- Detalle: 8 Envases vacíos recolectados
    INSERT INTO Detalle_Movimiento (
        id_movimiento, id_producto, cantidad, tipo_operacion,
        precio_unitario, subtotal
    ) VALUES (
        @id_mov_2, @id_prod_envase, 8, 'RECOLECCION', 0.00, 0.00
    );

    -- Envases vuelven a bodega y se descuentan del saldo del cliente
    UPDATE Producto SET stock_bodega = stock_bodega + 8 WHERE id_producto = @id_prod_envase;
    UPDATE Cliente SET saldo_envases = CASE WHEN saldo_envases >= 8 THEN saldo_envases - 8 ELSE 0 END
    WHERE id_cliente = @id_cli_2;

    -- Kardex entrada a bodega (stock resultante calculado, no fijo)
    INSERT INTO Kardex (
        fecha_hora, id_producto, tipo_movimiento, cantidad,
        stock_resultante, id_movimiento_referencia, id_usuario, motivo
    ) VALUES (
        DATEADD(hour, -1, GETDATE()), @id_prod_envase, 'ENTRADA', 8,
        (SELECT stock_bodega FROM Producto WHERE id_producto = @id_prod_envase),
        @id_mov_2, @id_usr, 'Recolección de Envases Movimiento #' + CAST(@id_mov_2 AS VARCHAR)
    );
END;

GO

PRINT 'Transacciones de prueba y flota vehicular registradas con éxito.';
