-- =============================================================================
-- scripts/seed_fase5.sql - Configuración de Empresa Fiscal y Facturas DGI
-- Sistema de Distribución y Control de Envases - Agencia Renacer
-- =============================================================================

USE AgenciaRenacer;
GO

SET NOCOUNT ON;

-- -----------------------------------------------------------------------------
-- 1. CONFIGURACIÓN FISCAL DE LA EMPRESA (DGI NICARAGUA)
-- -----------------------------------------------------------------------------
PRINT 'Configurando Datos Fiscales de Agencia Renacer...';

IF NOT EXISTS (SELECT 1 FROM Configuracion_Empresa)
BEGIN
    INSERT INTO Configuracion_Empresa (
        razon_social,
        nombre_comercial,
        ruc,
        direccion_matriz,
        telefono,
        email,
        actividad_economica,
        logo_path,
        serie_factura,
        correlativo_actual,
        fecha_inicio_actividades
    ) VALUES (
        'Agencia Renacer, S.A.',
        'Agencia Renacer',
        'J0310000000001',
        'Managua, Nicaragua - Reparto Central, Módulo 4, de la rotonda 2c al norte',
        '+505 2222-0000',
        'facturacion@agenciarenacer.com',
        'Distribución Mayorista de Bebidas y Gestión de Envases Retornables',
        '/static/img/logo-circulo.png',  -- logo oficial (static/img)
        'B-001',
        10,
        '2024-01-15'
    );
END
ELSE
BEGIN
    UPDATE Configuracion_Empresa
    SET razon_social = 'Agencia Renacer, S.A.',
        nombre_comercial = 'Agencia Renacer',
        ruc = 'J0310000000001',
        serie_factura = 'B-001',
        correlativo_actual = (SELECT COUNT(1) FROM Factura) + 10;
END;

GO

-- -----------------------------------------------------------------------------
-- 2. FACTURAS FISCALES DE EJEMPLO
-- -----------------------------------------------------------------------------
-- Bases creadas antes: el logo apuntaba a un archivo que no existe
UPDATE Configuracion_Empresa SET logo_path = '/static/img/logo-circulo.png'
WHERE logo_path IS NULL OR logo_path = '/static/img/logo.png';
GO

PRINT 'Vinculando y Asegurando Facturas Fiscales...';

-- Factura para movimientos existentes que no tengan factura
DECLARE @mov_id INT;

DECLARE mov_cursor CURSOR FOR
SELECT id_movimiento
FROM Movimiento
WHERE tipo_movimiento = 'VENTA'
  AND id_movimiento NOT IN (SELECT id_movimiento FROM Factura);

OPEN mov_cursor;
FETCH NEXT FROM mov_cursor INTO @mov_id;

WHILE @@FETCH_STATUS = 0
BEGIN
    DECLARE @subtotal DECIMAL(18,2) = (
        SELECT ISNULL(SUM(subtotal), 0)
        FROM Detalle_Movimiento
        WHERE id_movimiento = @mov_id
    );
    DECLARE @iva DECIMAL(18,2) = ROUND(@subtotal * 0.15, 2);
    DECLARE @total DECIMAL(18,2) = @subtotal + @iva;
    DECLARE @next_num VARCHAR(50) = 'B-001-' + RIGHT('00000' + CAST(@mov_id AS VARCHAR), 5);

    INSERT INTO Factura (
        id_movimiento, numero_factura, fecha_emision,
        subtotal, iva_porcentaje, iva_monto, total,
        metodo_pago, estado, observaciones
    ) VALUES (
        @mov_id, @next_num, GETDATE(),
        @subtotal, 15.00, @iva, @total,
        'Efectivo', 'EMITIDA', 'Factura generada en seed Fase 5'
    );

    FETCH NEXT FROM mov_cursor INTO @mov_id;
END;

CLOSE mov_cursor;
DEALLOCATE mov_cursor;

GO

PRINT 'Configuración DGI y facturas de ejemplo registradas con éxito.';
