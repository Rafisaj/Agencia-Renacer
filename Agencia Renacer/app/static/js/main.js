/* =============================================================================
   main.js - Lógica JavaScript global del Sistema Agencia Renacer
   ============================================================================= */

'use strict';

/* -----------------------------------------------------------------------------
   SEGURIDAD: escapar texto antes de insertarlo como HTML.
   Usar SIEMPRE que un dato de la base de datos o del usuario (nombres,
   direcciones, mensajes de error...) se meta en innerHTML o en plantillas `${}`.
   Ejemplo: el.innerHTML = '<b>' + escapeHtml(cliente.nombre) + '</b>';
   ----------------------------------------------------------------------------- */
function escapeHtml(valor) {
    return String(valor ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

/* -----------------------------------------------------------------------------
   SEGURIDAD: token CSRF en peticiones AJAX.
   Flask-WTF exige el token en todo POST. Los formularios HTML ya lo llevan
   como campo oculto; aquí se agrega automáticamente como cabecera X-CSRFToken
   a las peticiones fetch() y jQuery.ajax() que no sean GET.
   ----------------------------------------------------------------------------- */
const CSRF_TOKEN = document.querySelector('meta[name="csrf-token"]')?.content || '';

(function instalarCsrfEnFetch() {
    if (!CSRF_TOKEN || !window.fetch) return;
    const fetchOriginal = window.fetch.bind(window);
    window.fetch = (recurso, opciones = {}) => {
        const metodo = (opciones.method || 'GET').toUpperCase();
        if (!['GET', 'HEAD', 'OPTIONS'].includes(metodo)) {
            const cabeceras = new Headers(opciones.headers || {});
            if (!cabeceras.has('X-CSRFToken')) cabeceras.set('X-CSRFToken', CSRF_TOKEN);
            opciones = { ...opciones, headers: cabeceras };
        }
        return fetchOriginal(recurso, opciones);
    };
}());

if (window.jQuery && CSRF_TOKEN) {
    jQuery.ajaxSetup({
        beforeSend(xhr, ajustes) {
            if (!/^(GET|HEAD|OPTIONS)$/i.test(ajustes.type)) {
                xhr.setRequestHeader('X-CSRFToken', CSRF_TOKEN);
            }
        }
    });
}

document.addEventListener('DOMContentLoaded', () => {

    // -----------------------------------------------------------------------
    // Inicializar todas las tablas DataTables con configuración en español
    // -----------------------------------------------------------------------
    if (typeof $.fn.DataTable !== 'undefined') {
        $('table.datatable').DataTable({
            language: {
                url: '/static/vendor/datatables/es-ES.json'
            },
            responsive: true,
            pageLength: 15,
            order: [[0, 'desc']],
        });
    }

    // -----------------------------------------------------------------------
    // Toggle y Responsividad del Sidebar (Móvil, Tablet y Escritorio)
    // -----------------------------------------------------------------------
    const sidebarToggle = document.getElementById('sidebarToggle');
    const sidebarCloseBtn = document.getElementById('sidebarCloseBtn');
    const sidebarCollapseDesktopBtn = document.getElementById('sidebarCollapseDesktopBtn');
    const collapseChevron = document.getElementById('collapseChevron');
    const sidebar = document.getElementById('sidebar');
    const sidebarBackdrop = document.getElementById('sidebarBackdrop');
    const mainWrapper = document.getElementById('mainWrapper');

    function actualizarChevron() {
        if (!collapseChevron || !sidebar) return;
        if (sidebar.classList.contains('sidebar-collapsed')) {
            collapseChevron.classList.remove('bi-chevron-left');
            collapseChevron.classList.add('bi-chevron-right');
            if (sidebarCollapseDesktopBtn) sidebarCollapseDesktopBtn.title = 'Expandir menú lateral';
        } else {
            collapseChevron.classList.remove('bi-chevron-right');
            collapseChevron.classList.add('bi-chevron-left');
            if (sidebarCollapseDesktopBtn) sidebarCollapseDesktopBtn.title = 'Colapsar menú lateral';
        }
    }

    function toggleSidebarDesktop() {
        if (!sidebar) return;
        sidebar.classList.toggle('sidebar-collapsed');
        if (mainWrapper) mainWrapper.classList.toggle('main-expanded');
        actualizarChevron();
        localStorage.setItem(
            'sidebar_collapsed',
            sidebar.classList.contains('sidebar-collapsed')
        );
    }

    function cerrarSidebarMovil() {
        if (sidebar) sidebar.classList.remove('sidebar-open');
        if (sidebarBackdrop) sidebarBackdrop.classList.remove('active');
        document.body.style.overflow = '';
    }

    function abrirSidebarMovil() {
        if (sidebar) {
            sidebar.classList.remove('sidebar-collapsed');
            sidebar.classList.add('sidebar-open');
        }
        if (sidebarBackdrop) sidebarBackdrop.classList.add('active');
        document.body.style.overflow = 'hidden';
    }

    // Restaurar estado colapsado en escritorio si el usuario lo guardó
    if (window.innerWidth >= 992 && sidebar && mainWrapper) {
        const guardadoColapsado = localStorage.getItem('sidebar_collapsed') === 'true';
        if (guardadoColapsado) {
            sidebar.classList.add('sidebar-collapsed');
            mainWrapper.classList.add('main-expanded');
            actualizarChevron();
        }
    }

    if (sidebarToggle && sidebar) {
        sidebarToggle.addEventListener('click', (e) => {
            e.preventDefault();
            if (window.innerWidth < 992) {
                // Móvil o tablet: abre/cierra como drawer off-canvas
                if (sidebar.classList.contains('sidebar-open')) {
                    cerrarSidebarMovil();
                } else {
                    abrirSidebarMovil();
                }
            } else {
                // Escritorio: colapsa o expande el menú
                toggleSidebarDesktop();
            }
        });
    }

    if (sidebarCollapseDesktopBtn) {
        sidebarCollapseDesktopBtn.addEventListener('click', (e) => {
            e.preventDefault();
            toggleSidebarDesktop();
        });
    }

    if (sidebarCloseBtn) {
        sidebarCloseBtn.addEventListener('click', (e) => {
            e.preventDefault();
            cerrarSidebarMovil();
        });
    }

    if (sidebarBackdrop) {
        sidebarBackdrop.addEventListener('click', () => {
            cerrarSidebarMovil();
        });
    }

    // Cerrar sidebar al hacer clic en un enlace en móviles/tablets
    if (sidebar) {
        sidebar.querySelectorAll('.nav-link').forEach(link => {
            link.addEventListener('click', () => {
                if (window.innerWidth < 992) {
                    cerrarSidebarMovil();
                }
            });
        });
    }

    // Cerrar con tecla Escape
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && sidebar && sidebar.classList.contains('sidebar-open')) {
            cerrarSidebarMovil();
        }
    });

    // Limpiar clases al redimensionar la ventana
    window.addEventListener('resize', () => {
        if (window.innerWidth >= 992) {
            cerrarSidebarMovil();
        }
    });

    // -----------------------------------------------------------------------
    // Tooltips de Bootstrap (activar todos)
    // -----------------------------------------------------------------------
    const tooltipEls = document.querySelectorAll('[data-bs-toggle="tooltip"]');
    tooltipEls.forEach(el => new bootstrap.Tooltip(el));

});
