# Agencia Renacer — Bitácora de cambios

Registro de todo lo que se ha editado, con la fecha. Cada fecha lleva un resumen de qué se hizo y para qué, y luego el detalle. Lo más reciente va arriba.
Copia de seguridad de la versión original: `D:\Proyecto AED - Copia de seguridad (2026-10-23)`
(incluye la base de datos en `Base de datos\AgenciaRenacer_antes_cambios.bak`).

---

## 2026-11-01

**Resumen:** Se publicó el proyecto en GitHub para tenerlo respaldado en la nube y poder compartirlo (portafolio). No se cambió nada del código ni de la base de datos; solo se configuró el repositorio remoto y se verificó que no se suba información sensible.

**Publicación en GitHub**
- Se creó el repositorio **público** `proyecto-aed-agencia-renacer` en la cuenta `mattprrz`: https://github.com/mattprrz/proyecto-aed-agencia-renacer
- Se conectó el repositorio local (`git remote add origin ...`) y se renombró la rama `master` a `main` (convención actual de GitHub).
- Se subió todo el historial (8 commits) con `git push -u origin main`.
- **Seguridad verificada antes de subir:** el archivo `.env` (con `SECRET_KEY` y la configuración de la base de datos) **NO** se sube — está en `.gitignore`. Solo se publica `.env.example`. Tampoco se suben `venv/`, `__pycache__/` ni logs.

**Limpieza de autoría del historial**
- Se reescribió el historial para que **todos los commits queden a nombre de Mateo**, ligados a la cuenta de GitHub `mattprrz` (correo privado `@users.noreply.github.com`), para que cuenten en el perfil.
- Se quitó cualquier línea de atribución a Claude de los commits; de aquí en adelante los commits no la llevan.

**README del proyecto**
- Se agregó `README.md` en la raíz con: descripción, características, tecnologías, estructura, requisitos, pasos de instalación/configuración, cómo ejecutar, usuarios de prueba y autor. Esto para que el repositorio se vea completo y profesional en GitHub.

---

## 2026-10-29

**Resumen:** Se dejó el proyecto listo para la pre-defensa, con un inicio de un solo clic y accesos rápidos para mostrar la base de datos y el código, para no tener que levantar nada a mano el día de la presentación.

**Scripts de arranque y guía**
- `Iniciar Agencia Renacer.bat` mejorado: enciende SQL Server, arranca la app, **espera a que el servidor responda** y recién entonces abre el navegador (antes abría el navegador antes de tiempo y salía "no se puede conectar").
- Acceso directo en el Escritorio: **"Agencia Renacer - INICIAR"**.
- `Ver base de datos en SSMS.bat`: abre SSMS ya conectado a `AgenciaRenacer` (encendiendo SQL si hace falta).
- `Ver codigo en VS Code.bat`: abre el proyecto en VS Code.
- `Detener todo.bat`: cierra la app y apaga SQL Server.
- `GUIA PRE-DEFENSA.md`: guía paso a paso (iniciar, mostrar BD, mostrar código, recorrido sugerido, apagar y solución de problemas).
- Probado de punta a punta: SQL encendido, login de admin entra al dashboard y la base responde.

---

## 2026-10-28

**Resumen:** Se rediseñó el formato de impresión del reporte de ventas y facturación fiscal, para que al imprimirlo salga como un documento formal y profesional en lugar del formato pequeño y apretado que tenía antes.

**Impresión del reporte de ventas (`reportes/ventas_dia.html`)**
- Se reescribió el CSS de impresión: tipografía legible (antes 7–8 pt, ahora 9–18 pt), buen espaciado y colores institucionales (azul marino).
- Se quitó el recorte forzado a una sola hoja (`max-height` + `overflow:hidden`) que cortaba el contenido; ahora, si hay muchas transacciones, el reporte usa varias hojas y el encabezado de la tabla se repite en cada una.
- Encabezado con logo grande, datos de la empresa y ficha del documento; tarjetas de resumen (Total facturado, Subtotal, IVA, Comprobantes) legibles; tabla contable clara; pie con firmas (Administración y Gerencia) y sello de control fiscal.
- Se ocultan en la impresión los controles de la tabla ("Mostrar registros", "Buscar", paginación) y las flechas de ordenamiento, que antes se colaban en el papel.
- Verificado generando la vista de impresión real en el navegador.

---

## 2026-10-24

**Resumen:** Se agregó el logo de la empresa en toda la aplicación y se validaron las fechas de los reportes, para que el sistema tenga la imagen de Agencia Renacer en pantallas y facturas, y para que una fecha mal escrita ya no tumbe la página.

**Validación de fechas en los reportes**
- Nuevo `app/utils/validators.py`: acepta solo fechas con formato AAAA-MM-DD.
- Usado en el reporte de ventas y en el historial de facturas. Una fecha inválida ya no provoca error 500; usa el rango por defecto. El filtro de estado de facturas también se valida.

**Logo de la empresa**
- Copiado `logo.jpg` de la USB a `static/img/logo.jpg` y generadas versiones recortadas: `logo-circulo.png`, `favicon.png`, `favicon.ico`, `apple-touch-icon.png`.
- Aparece en: login, barra lateral, pestaña del navegador, facturas (ver / imprimir / factura de venta) y reporte de ventas impreso.
- Las facturas usan el logo que el Admin suba en Configuración; si no hay, el oficial.

---

## 2026-10-23

**Resumen:** Se montó el proyecto en la PC (Python, SQL Server y SSMS) para poder ejecutarlo, y se hizo una revisión completa que corrigió fallos de seguridad, reglas de negocio y de la base de datos, dejó la app funcionando sin internet y agregó pruebas automáticas, para que el sistema sea seguro, correcto y confiable antes de usarlo o presentarlo.

**Montaje del entorno en la PC** (sin tocar código)
- Proyecto copiado a `D:\repositorios\pruebas\AED Proyecto`.
- Instalados en el disco D: Python 3.11, SQL Server 2025 Express, ODBC Driver 18 y SQL Server Management Studio.
- Base `AgenciaRenacer` creada con datos de prueba.
- SQL Server puesto en inicio manual (no arranca con la PC); tarea de actualización de SSMS desactivada.
- Archivos `Iniciar Agencia Renacer.bat` y `Apagar SQL Server.bat`.

**Seguridad** — para que nadie haga lo que no le toca ni manipule precios
- Permisos por rol en todas las rutas (antes solo `/admin` y `/chofer` los tenían) y el menú muestra solo lo permitido.
- El precio se toma SIEMPRE del catálogo; el precio que manda el navegador se ignora.
- Protección CSRF en todos los formularios y peticiones AJAX (Flask-WTF).
- Logout solo por POST.
- Login: bloqueo de 5 minutos tras 5 intentos fallidos, sesión nueva al entrar y sin redirecciones externas.
- Servidor en `127.0.0.1` (solo esta PC); el modo debug se apaga solo si se expone a la red.
- `SECRET_KEY` aleatoria en `.env` (y `.env.example` como plantilla).
- Datos de la BD escapados antes de insertarlos como HTML (XSS).
- El logo subido se valida como imagen real (PNG/JPG).

**Reglas de negocio** — para que las cuentas (stock, dinero, envases) siempre cuadren
- Anular una factura revierte stock, Kardex, envases del cliente y deuda (si fue a crédito).
- Nueva función de **abonos**: registrar pagos de clientes con deuda (tabla `Pago_Cliente`).
- Dashboard sin facturas anuladas.
- Dinero calculado con `Decimal` (2 decimales).
- Todas las validaciones (stock, límite de envases y de crédito) ocurren antes de escribir en la BD.
- Las recolecciones solas se guardan como `RECOLECCION` y no generan factura.
- Chofer: el formulario enviaba el tipo `VENTA` (que la BD rechaza); ahora envía `ENTREGA`. Precio de solo lectura, total con IVA y el monto cobrado no puede superar el total (al crédito se registra 0).

**Base de datos** — para poder crearla de forma segura en cualquier PC
- Script principal idempotente (se puede ejecutar varias veces) y que actualiza bases existentes.
- Una sola definición de `Ruta_Diaria` / `Detalle_Ruta`; se quitaron los índices duplicados.
- Restricciones: estado del movimiento, cantidades > 0, montos no negativos.
- Índices en movimientos, Kardex, facturas y abonos.
- Seed nuevo `seed_fase1_usuarios.sql` con usuarios y contraseñas reales; facturas en formato `B-001-00001`; el seed de fase 4 ahora sí descuenta stock y actualiza saldos.

**Frontend** — para que funcione sin internet y el código quede ordenado
- Bootstrap, iconos, DataTables, Chart.js, jQuery y la fuente Inter se sirven desde `static/vendor` (funciona sin internet).
- El JavaScript de *Nueva venta* y *Entrega del chofer* pasó a `static/js/ventas_nueva.js` y `static/js/chofer_entrega.js`.

**Pruebas** — para comprobar que todo lo anterior funciona y seguir comprobándolo
- `tests/test_reglas_negocio.py` y `tests/test_seguridad_web.py` nuevos: 65 pruebas en total (23 originales + 42 nuevas), todas pasan.

---

## Referencia

**Cómo crear o actualizar la base de datos**
```
cd "Agencia Renacer"
venv\Scripts\python.exe scripts\crear_base_datos.py          (crea o actualiza, sin borrar datos)
venv\Scripts\python.exe scripts\crear_base_datos.py --reset  (borra y crea de cero)
```

Usuarios de prueba: `admin/admin123`, `vendedor1/venta123`, `chofer1/chofer123`, `bodega1/bodega123`.

**Permisos por rol**

| Módulo | Admin | Vendedor | Bodeguero | Chofer |
|---|:-:|:-:|:-:|:-:|
| Ventas (nueva, historial, detalle) | ✔ | ✔ | | solo sus entregas |
| Facturas (ver / imprimir) | ✔ | ✔ | | |
| Anular factura | ✔ | | | |
| Clientes (ver, crear, editar, abonos) | ✔ | ✔ | | |
| Desactivar cliente | ✔ | | | |
| Productos (ver) | ✔ | ✔ | ✔ | |
| Productos y categorías (crear / editar) | ✔ | | ✔ | |
| Desactivar producto / borrar categoría | ✔ | | | |
| Reportes de ventas y envases | ✔ | ✔ | | |
| Reporte de inventario | ✔ | | ✔ | |
| Administración (usuarios, vehículos, configuración) | ✔ | | | |
| Módulo del chofer | | | | ✔ |
