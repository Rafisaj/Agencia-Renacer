-- =============================================================================
-- scripts/seed_fase1_usuarios.sql - Roles y usuarios iniciales
-- Sistema de Distribución y Control de Envases - Agencia Renacer
--
-- Debe ejecutarse ANTES de los demás seeds (fase4 necesita el usuario 'admin').
-- Las contraseñas ya van hasheadas con werkzeug (scrypt), igual que en la app.
--
--   Usuario     Contraseña   Rol
--   admin       admin123     Admin
--   vendedor1   venta123     Vendedor
--   chofer1     chofer123    Chofer
--   bodega1     bodega123    Bodeguero
--
-- IMPORTANTE: son contraseñas de PRUEBA. Cámbielas desde "Mi Perfil"
-- si el sistema se usa con datos reales.
-- =============================================================================

USE AgenciaRenacer;
GO

SET NOCOUNT ON;

-- 1. Roles
IF NOT EXISTS (SELECT 1 FROM Rol WHERE nombre_rol = 'Admin')
    INSERT INTO Rol (nombre_rol, descripcion) VALUES ('Admin', N'Administrador del Sistema - Acceso completo');
IF NOT EXISTS (SELECT 1 FROM Rol WHERE nombre_rol = 'Vendedor')
    INSERT INTO Rol (nombre_rol, descripcion) VALUES ('Vendedor', N'Vendedor de Ruta y Mostrador - Ventas, clientes y abonos');
IF NOT EXISTS (SELECT 1 FROM Rol WHERE nombre_rol = 'Bodeguero')
    INSERT INTO Rol (nombre_rol, descripcion) VALUES ('Bodeguero', N'Control de Bodega - Productos, categorías e inventario');
IF NOT EXISTS (SELECT 1 FROM Rol WHERE nombre_rol = 'Chofer')
    INSERT INTO Rol (nombre_rol, descripcion) VALUES ('Chofer', N'Chofer de Distribución - Rutas y entregas en campo');
GO

-- 2. Usuarios
DECLARE @admin INT     = (SELECT id_rol FROM Rol WHERE nombre_rol = 'Admin');
DECLARE @vendedor INT  = (SELECT id_rol FROM Rol WHERE nombre_rol = 'Vendedor');
DECLARE @chofer INT    = (SELECT id_rol FROM Rol WHERE nombre_rol = 'Chofer');
DECLARE @bodeguero INT = (SELECT id_rol FROM Rol WHERE nombre_rol = 'Bodeguero');

IF NOT EXISTS (SELECT 1 FROM Usuario WHERE nombre_usuario = 'admin')
    INSERT INTO Usuario (nombre_usuario, nombre_completo, password_hash, id_rol, estado) VALUES (
        'admin', N'Administrador del Sistema',
        'scrypt:32768:8:1$fdanDh7OOBcR3ZF7$2d72bdfb05718700f28f1340a097cf6354f3f27f13ef584bfd34f5f1b729358cd8a667da40f32201a572d212acbbfbcbcb7dcc3363d8f5d3245de302efa7bd9f',
        @admin, 1);

IF NOT EXISTS (SELECT 1 FROM Usuario WHERE nombre_usuario = 'vendedor1')
    INSERT INTO Usuario (nombre_usuario, nombre_completo, password_hash, id_rol, estado) VALUES (
        'vendedor1', N'Juan Carlos Pérez López',
        'scrypt:32768:8:1$OIVpLLpYyhJT0B06$0cfccfd825fa08466b0be05e08dd96b7043920fdffc875cfe5718f88507f24ea2221780ec02abec5c1e816d4f1783c720d455b00e570c953da1b9c4dd3e29c93',
        @vendedor, 1);

IF NOT EXISTS (SELECT 1 FROM Usuario WHERE nombre_usuario = 'chofer1')
    INSERT INTO Usuario (nombre_usuario, nombre_completo, password_hash, id_rol, estado) VALUES (
        'chofer1', N'Chofer de Prueba',
        'scrypt:32768:8:1$LoMZLe4wqKyCohQW$3071d96e0e82c6ef7f458a47b41c8f88ab948427d8168820200077ec0be091755a8f6b79c042f5f08f57f3e6b365a7792cc47cffd9a298b6c7e59dabcd396f84',
        @chofer, 1);

IF NOT EXISTS (SELECT 1 FROM Usuario WHERE nombre_usuario = 'bodega1')
    INSERT INTO Usuario (nombre_usuario, nombre_completo, password_hash, id_rol, estado) VALUES (
        'bodega1', N'Bodeguero de Prueba',
        'scrypt:32768:8:1$JxcE9gK4IGBLeBQq$300a440581c067738ae7dd87f6b9bbd376f1a697f072e3c0a80cc7cbec0c311d3572930a5b6f63b5d5f289a5535c5237e25330e59c2682af0a53a715ee323833',
        @bodeguero, 1);

-- El seed anterior dejaba a vendedor1 con un hash de relleno que no permitía entrar
UPDATE Usuario
SET password_hash = 'scrypt:32768:8:1$OIVpLLpYyhJT0B06$0cfccfd825fa08466b0be05e08dd96b7043920fdffc875cfe5718f88507f24ea2221780ec02abec5c1e816d4f1783c720d455b00e570c953da1b9c4dd3e29c93'
WHERE nombre_usuario = 'vendedor1' AND password_hash LIKE '%placeholder%';
GO

PRINT 'Roles y usuarios iniciales listos.';
GO
