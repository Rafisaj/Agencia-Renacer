-- =============================================================================
-- scripts/seed_fase6.sql - Verificación del Módulo de Administración
-- Fase 6: Roles y usuarios.
-- Sistema de Distribución y Control de Envases - Agencia Renacer
--
-- NOTA: Desde la revisión, los roles y los usuarios de prueba (admin, vendedor1,
-- chofer1, bodega1) se crean en seed_fase1_usuarios.sql con contraseñas reales
-- hasheadas. Este script ya no inserta el usuario con hash de relleno que
-- impedía iniciar sesión; solo asegura los roles y muestra el resultado.
-- =============================================================================

USE AgenciaRenacer;
GO

SET NOCOUNT ON;

-- Roles (por si se ejecuta este script solo)
IF NOT EXISTS (SELECT 1 FROM Rol WHERE nombre_rol = 'Admin')
    INSERT INTO Rol (nombre_rol, descripcion) VALUES ('Admin', N'Administrador del Sistema - Acceso completo');
IF NOT EXISTS (SELECT 1 FROM Rol WHERE nombre_rol = 'Vendedor')
    INSERT INTO Rol (nombre_rol, descripcion) VALUES ('Vendedor', N'Vendedor de Ruta y Mostrador - Ventas, clientes y abonos');
IF NOT EXISTS (SELECT 1 FROM Rol WHERE nombre_rol = 'Bodeguero')
    INSERT INTO Rol (nombre_rol, descripcion) VALUES ('Bodeguero', N'Control de Bodega - Productos, categorías e inventario');
IF NOT EXISTS (SELECT 1 FROM Rol WHERE nombre_rol = 'Chofer')
    INSERT INTO Rol (nombre_rol, descripcion) VALUES ('Chofer', N'Chofer de Distribución - Rutas y entregas en campo');
GO

PRINT 'Seed Fase 6 completado.';
PRINT '';
PRINT 'Usuarios disponibles:';
SELECT u.nombre_usuario, u.nombre_completo, r.nombre_rol,
       CASE WHEN u.estado = 1 THEN 'Activo' ELSE 'Inactivo' END AS estado
FROM Usuario u
INNER JOIN Rol r ON u.id_rol = r.id_rol
ORDER BY r.nombre_rol, u.nombre_usuario;

PRINT '';
PRINT 'Roles disponibles:';
SELECT id_rol, nombre_rol, descripcion FROM Rol ORDER BY nombre_rol;
GO
