/* =============================================================================
   chofer_entrega.js - Registro de entrega en campo (templates/chofer/ruta/entrega_nueva.html)
   Movido desde la plantilla para mantener HTML y JavaScript separados.
   Los precios salen del catálogo (campo de solo lectura) y el total incluye IVA,
   igual que el cálculo del servidor.
   ============================================================================= */

/* ==========================================================
   DATOS
   ========================================================== */
const PRODUCTOS = JSON.parse(document.getElementById('productos-data').textContent || '[]');

// Mapa rápido: id_producto → datos
const PROD_MAP = {};
PRODUCTOS.forEach(p => { PROD_MAP[p.id_producto] = p; });

// Mismas reglas que VentaService (servidor):
//  - Recolección: no se cobra.
//  - Envase vacío entregado: es un préstamo, no se cobra.
//  - Resto: precio de venta del catálogo.  Total = subtotal + IVA 15%.
const IVA_PORCENTAJE = 15;
function precioCatalogo(opt, tipo) {
    if (!opt || !opt.value || tipo === 'RECOLECCION') return 0;
    if ((opt.dataset.categoria || '').includes('envase')) return 0;
    return parseFloat(opt.dataset.precio || 0);
}

/* ==========================================================
   SELECTOR DE CLIENTE
   ========================================================== */
const searchInput    = document.getElementById('cliente-search-input');
const dropdown       = document.getElementById('cliente-dropdown');
const idHidden       = document.getElementById('id_cliente_hidden');
const infoCard       = document.getElementById('cliente-info-card');
const btnCambiar     = document.getElementById('btn-cambiar-cliente');
const btnCargarWrap  = document.getElementById('btn-cargar-pedido-wrap');
const btnCargarPed   = document.getElementById('btn-cargar-pedido');

// Todas las opciones
const allOptions = Array.from(dropdown.querySelectorAll('.cliente-option'));

function showDropdown() { dropdown.style.display = 'block'; }
function hideDropdown() { dropdown.style.display = 'none'; }

function normalizarTexto(txt) {
    return (txt || '').toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").trim();
}

// Filtrar al escribir (insensible a mayúsculas y tildes)
searchInput.addEventListener('input', () => {
    const q = normalizarTexto(searchInput.value);
    let anyVisible = false;
    allOptions.forEach(opt => {
        const fullText = normalizarTexto(
            (opt.dataset.nombre || '') + ' ' +
            (opt.dataset.contacto || '') + ' ' +
            (opt.dataset.ruc || '') + ' ' +
            (opt.dataset.telefono || '') + ' ' +
            (opt.dataset.direccion || '')
        );
        const match = !q || fullText.includes(q);
        opt.style.display = match ? '' : 'none';
        if (match) anyVisible = true;
    });
    showDropdown();
});

searchInput.addEventListener('focus', () => {
    if (!idHidden.value) {
        allOptions.forEach(opt => opt.style.display = '');
        showDropdown();
    }
});

searchInput.addEventListener('click', () => {
    if (!idHidden.value) {
        allOptions.forEach(opt => opt.style.display = '');
        showDropdown();
    }
});

document.addEventListener('click', e => {
    if (!e.target.closest('.cliente-select-wrapper')) hideDropdown();
});

// Seleccionar cliente
allOptions.forEach(opt => {
    opt.addEventListener('click', () => {
        seleccionarCliente(opt.dataset);
    });
});

function seleccionarCliente(data) {
    idHidden.value = data.id;
    searchInput.value = data.nombre;
    hideDropdown();
    searchInput.style.display = 'none';

    // Rellenar card
    document.getElementById('ci-nombre').textContent = data.nombre || '—';

    const elContacto = document.getElementById('ci-contacto');
    if (data.contacto && data.contacto.trim()) {
        elContacto.innerHTML = '<i class="bi bi-person me-1"></i>Contacto: ' + escapeHtml(data.contacto);
        elContacto.style.display = 'inline-block';
    } else {
        elContacto.style.display = 'none';
    }

    document.getElementById('ci-telefono').textContent  = data.telefono || 'Sin teléfono';
    document.getElementById('ci-direccion').textContent = data.direccion || 'Sin dirección';

    const badgeEnv = document.getElementById('ci-badge-envases');
    const badgeDin = document.getElementById('ci-badge-dinero');

    const env = parseInt(data.saldoEnvases || 0);
    let envClass = 'bg-success-subtle text-success';
    if (env > 20) envClass = 'bg-danger-subtle text-danger';
    else if (env > 10) envClass = 'bg-warning-subtle text-warning';
    badgeEnv.className = 'badge ' + envClass;
    badgeEnv.textContent = env + ' envases pendientes';

    const din = parseFloat(data.saldoDinero || 0);
    if (din > 0) {
        badgeDin.textContent = 'Deuda: C$ ' + din.toFixed(2);
        badgeDin.style.display = '';
    } else {
        badgeDin.style.display = 'none';
    }

    infoCard.style.display = 'block';
    btnCargarWrap.style.display = 'block';
    actualizarBotonSubmit();

    // Guardar referencia inicial
    clienteSeleccionadoData = {
        id: data.id,
        nombre: data.nombre,
        saldoEnvases: env,
        saldoDinero: din,
        envases_pendientes: []
    };
    actualizarSaldosProyectadosChofer();

    // Consultar detalle en tiempo real de envases que debe este cliente
    fetch(`/ventas/api/clientes/${data.id}`)
        .then(r => r.json())
        .then(res => {
            if (res.ok && res.data) {
                clienteSeleccionadoData = {
                    id: res.data.id_cliente,
                    nombre: res.data.nombre_comercial,
                    saldoEnvases: res.data.saldo_envases,
                    saldoDinero: res.data.saldo_dinero,
                    envases_pendientes: res.data.envases_pendientes || []
                };

                const saldoEnvasesActual = clienteSeleccionadoData.saldoEnvases;
                badgeEnv.textContent = saldoEnvasesActual + ' envases pendientes';
                actualizarSaldosProyectadosChofer();

                // SALTO AUTOMÁTICO PARA CHOFER
                if (saldoEnvasesActual > 0) {
                    setTimeout(() => {
                        abrirModalRetornoChofer();
                    }, 200);
                }
            }
        })
        .catch(err => {
            console.error('Error al cargar envases pendientes:', err);
            if (env > 0) {
                setTimeout(() => {
                    abrirModalRetornoChofer();
                }, 200);
            }
        });
}

// Preselección por query param
const preId = idHidden.value;
if (preId) {
    const preOpt = allOptions.find(o => o.dataset.id === preId);
    if (preOpt) seleccionarCliente(preOpt.dataset);
}

btnCambiar.addEventListener('click', () => {
    idHidden.value = '';
    searchInput.value = '';
    searchInput.style.display = '';
    infoCard.style.display = 'none';
    btnCargarWrap.style.display = 'none';
    clienteSeleccionadoData = null;
    // Mostrar todas las opciones
    allOptions.forEach(o => o.style.display = '');
    searchInput.focus();
    actualizarBotonSubmit();
    actualizarSaldosProyectadosChofer();
});

/* ==========================================================
   CARGAR PEDIDO PENDIENTE (API)
   ========================================================== */
btnCargarPed.addEventListener('click', async () => {
    const id = idHidden.value;
    if (!id) return;

    btnCargarPed.disabled = true;
    btnCargarPed.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span> Cargando…';

    try {
        const resp = await fetch(`/chofer/api/pedido-pendiente/${id}`);
        const data = await resp.json();

        if (data.ok && data.tiene_pedido && data.productos.length) {
            // Limpiar filas actuales
            limpiarFilas();
            data.productos.forEach(p => {
                agregarFila(p.id_producto, p.cantidad, p.tipo_operacion, p.precio_unitario);
            });
            btnCargarPed.style.display = 'none';
        } else if (data.ok && !data.tiene_pedido) {
            btnCargarPed.innerHTML = '<i class="bi bi-info-circle me-1"></i> No hay pedido pendiente';
            btnCargarPed.disabled = true;
        } else {
            btnCargarPed.innerHTML = '<i class="bi bi-exclamation-triangle me-1"></i> Error al cargar';
            btnCargarPed.disabled = false;
        }
    } catch {
        btnCargarPed.innerHTML = '<i class="bi bi-wifi-off me-1"></i> Sin conexión';
        btnCargarPed.disabled = false;
    }
});

/* ==========================================================
   TABLA DE PRODUCTOS
   ========================================================== */
let rowCount = 0;
const tbody  = document.getElementById('tbody-productos');
const emptyRow = document.getElementById('empty-row');

function buildProductOptions(selectedId) {
    let opts = '<option value="">— Seleccionar producto —</option>';
    PRODUCTOS.forEach(p => {
        const stock = p.stock_bodega ?? 0;
        const label = escapeHtml(`${p.nombre} (Stock: ${stock})`);
        opts += `<option value="${escapeHtml(p.id_producto)}"
                         data-precio="${escapeHtml(p.precio_venta || 0)}"
                         data-categoria="${escapeHtml(String(p.categoria_nombre || '').toLowerCase())}"
                         data-stock="${escapeHtml(stock)}"
                         ${String(p.id_producto) === String(selectedId) ? 'selected' : ''}>
                    ${label}
                 </option>`;
    });
    return opts;
}

function limpiarFilas() {
    tbody.querySelectorAll('.prod-row').forEach(r => r.remove());
    rowCount = 0;
    emptyRow.style.display = '';
    actualizarTotal();
    actualizarBotonSubmit();
}

function agregarFila(prodId = '', cantidad = 1, tipoOp = 'ENTREGA', precio = 0) {
    const id = ++rowCount;
    emptyRow.style.display = 'none';

    const tr = document.createElement('tr');
    tr.classList.add('prod-row');
    tr.dataset.rowId = id;
    tr.innerHTML = `
        <td>
            <select name="id_producto[]"
                    class="prod-select"
                    data-row="${id}" required>
                ${buildProductOptions(prodId)}
            </select>
        </td>
        <td>
            <input type="number"
                   name="cantidad[]"
                   class="prod-cantidad"
                   data-row="${id}"
                   value="${cantidad}"
                   min="1" step="1" required>
        </td>
        <td>
            <select name="tipo_operacion[]"
                    class="prod-tipo"
                    data-row="${id}">
                <option value="ENTREGA"     ${tipoOp !== 'RECOLECCION' ? 'selected' : ''}>Entrega</option>
                <option value="RECOLECCION" ${tipoOp === 'RECOLECCION' ? 'selected' : ''}>Recolección</option>
            </select>
        </td>
        <td>
            <input type="number"
                   name="precio_unitario[]"
                   class="prod-precio"
                   data-row="${id}"
                   value="${parseFloat(precio).toFixed(2)}"
                   min="0" step="0.01" required readonly tabindex="-1"
                   title="Precio oficial del catálogo">
        </td>
        <td>
            <span class="prod-subtotal text-muted" data-row="${id}"
                  style="font-size:.82rem;font-weight:600">
                C$ 0.00
            </span>
        </td>
        <td>
            <button type="button" class="btn-remove-row remove-prod-row"
                    data-row="${id}" title="Quitar">
                <i class="bi bi-trash3"></i>
            </button>
        </td>
    `;
    tbody.appendChild(tr);

    // Si ya viene con producto seleccionado, auto-rellenar precio
    if (prodId) {
        const sel = tr.querySelector('.prod-select');
        const selOpt = sel.querySelector(`option[value="${prodId}"]`);
        tr.querySelector('.prod-precio').value = precioCatalogo(selOpt, tipoOp).toFixed(2);
        recalcRow(tr);
    }

    bindRow(tr);
    actualizarTotal();
    actualizarBotonSubmit();
    return tr;
}

function bindRow(tr) {
    const sel    = tr.querySelector('.prod-select');
    const cant   = tr.querySelector('.prod-cantidad');
    const precio = tr.querySelector('.prod-precio');
    const btnDel = tr.querySelector('.remove-prod-row');

    // Al cambiar producto → rellenar precio
    sel.addEventListener('change', () => {
        const opt = sel.options[sel.selectedIndex];
        const tipoActual = tr.querySelector('.prod-tipo').value;
        precio.value = precioCatalogo(opt, tipoActual).toFixed(2);
        recalcRow(tr);
        actualizarTotal();
        actualizarBotonSubmit();
    });

    // Al cambiar tipo de operación (Entrega vs Recolección)
    const selTipo = tr.querySelector('.prod-tipo');
    if (selTipo) {
        selTipo.addEventListener('change', () => {
            precio.value = precioCatalogo(sel.options[sel.selectedIndex], selTipo.value).toFixed(2);
            recalcRow(tr);
            actualizarTotal();
            actualizarSaldosProyectadosChofer();
        });
    }

    cant.addEventListener('input', ()   => { recalcRow(tr); actualizarTotal(); actualizarBotonSubmit(); actualizarSaldosProyectadosChofer(); });
    precio.addEventListener('input', () => { recalcRow(tr); actualizarTotal(); actualizarBotonSubmit(); });

    btnDel.addEventListener('click', () => {
        tr.remove();
        if (!tbody.querySelector('.prod-row')) emptyRow.style.display = '';
        actualizarTotal();
        actualizarBotonSubmit();
        actualizarSaldosProyectadosChofer();
    });
}

function recalcRow(tr) {
    const tipo = tr.querySelector('.prod-tipo').value;
    if (tipo === 'RECOLECCION') {
        tr.querySelector('.prod-precio').value = '0.00';
    }
    const cant   = parseFloat(tr.querySelector('.prod-cantidad').value) || 0;
    const precio = parseFloat(tr.querySelector('.prod-precio').value)   || 0;
    const sub    = tipo === 'RECOLECCION' ? 0 : cant * precio;
    tr.querySelector('.prod-subtotal').textContent = 'C$ ' + sub.toFixed(2);
}

function actualizarTotal() {
    let subtotal = 0;
    tbody.querySelectorAll('.prod-row').forEach(tr => {
        const cant  = parseFloat(tr.querySelector('.prod-cantidad').value) || 0;
        const prec  = parseFloat(tr.querySelector('.prod-precio').value)   || 0;
        const tipo  = tr.querySelector('.prod-tipo').value;
        if (tipo !== 'RECOLECCION') subtotal += cant * prec;
    });
    subtotal = Math.round(subtotal * 100) / 100;
    const iva = Math.round(subtotal * IVA_PORCENTAJE) / 100;
    const total = subtotal + iva;
    document.getElementById('total-display').textContent = 'C$ ' + total.toFixed(2);
    document.getElementById('cant-productos-display').textContent = tbody.querySelectorAll('.prod-row').length;

    // Auto-rellenar monto_cobrado si está vacío
    const mc = document.getElementById('monto_cobrado');
    if (esCredito()) {
        mc.value = '0.00';
    } else if (!mc.value || mc.dataset.autoFilled === 'true') {
        mc.value = total.toFixed(2);
        mc.dataset.autoFilled = 'true';
    }

    actualizarSaldosProyectadosChofer();
}

/* ==========================================================
   LÓGICA DEL MODAL DE RETORNO PARA CHOFER
   ========================================================== */
let modalRetornoChoferInstance = null;
const modalChoferElement = document.getElementById('modalRetornoEnvasesChofer');
if (modalChoferElement && window.bootstrap) {
    modalRetornoChoferInstance = bootstrap.Modal.getOrCreateInstance(modalChoferElement);
}

const modalChoferCliNombre   = document.getElementById('modal-chofer-cli-nombre');
const modalChoferBadgeEnvases = document.getElementById('modal-chofer-badge-envases');
const modalChoferSaldoActual = document.getElementById('modal-chofer-saldo-actual');
const modalChoferSelectEnvase = document.getElementById('modal-chofer-select-envase');
const modalChoferCantidad    = document.getElementById('modal-chofer-cantidad');
const modalChoferAtajos      = document.getElementById('modal-chofer-atajos');
const modalChoferCalcActual  = document.getElementById('modal-chofer-calc-actual');
const modalChoferCalcRecolecta = document.getElementById('modal-chofer-calc-recolecta');
const modalChoferCalcSaldo   = document.getElementById('modal-chofer-calc-saldo');
const btnModalChoferMenos    = document.getElementById('btn-modal-chofer-menos');
const btnModalChoferMas      = document.getElementById('btn-modal-chofer-mas');
const btnModalChoferConfirmar = document.getElementById('btn-modal-chofer-confirmar');
const btnModalRetornoChoferTrigger = document.getElementById('btn-modal-retorno-chofer');

let clienteSeleccionadoData = null;

function abrirModalRetornoChofer() {
    if (!clienteSeleccionadoData) return;

    const saldo = parseInt(clienteSeleccionadoData.saldoEnvases || 0);

    modalChoferCliNombre.textContent = clienteSeleccionadoData.nombre || '—';
    modalChoferBadgeEnvases.textContent = saldo + ' Pendientes';
    modalChoferSaldoActual.textContent = saldo;

    // 1. Poblar el select ÚNICAMENTE con los envases que debe este cliente
    modalChoferSelectEnvase.innerHTML = '';
    const pendientes = clienteSeleccionadoData.envases_pendientes || [];

    if (pendientes.length > 0) {
        pendientes.forEach((item, idx) => {
            const opt = document.createElement('option');
            opt.value = item.id_producto;
            opt.dataset.nombre = item.nombre;
            opt.dataset.codigo = item.codigo;
            opt.dataset.max = item.cantidad_pendiente;
            opt.textContent = `${item.codigo} - ${item.nombre} (Debe: ${item.cantidad_pendiente} unidades)`;
            if (idx === 0) opt.selected = true;
            modalChoferSelectEnvase.appendChild(opt);
        });
    } else if (saldo > 0) {
        const opt = document.createElement('option');
        opt.value = '';
        opt.dataset.max = saldo;
        opt.textContent = `Envase Retornable (${saldo} pendientes)`;
        modalChoferSelectEnvase.appendChild(opt);
    } else {
        const opt = document.createElement('option');
        opt.value = '';
        opt.dataset.max = 0;
        opt.textContent = 'Este cliente no tiene envases pendientes';
        modalChoferSelectEnvase.appendChild(opt);
    }

    // 2. Función para actualizar botones y límites según el envase seleccionado
    function actualizarSeleccionEnvaseChofer() {
        const opt = modalChoferSelectEnvase.options[modalChoferSelectEnvase.selectedIndex];
        const maxProducto = opt && opt.dataset.max ? parseInt(opt.dataset.max, 10) : saldo;

        modalChoferCantidad.max = maxProducto;
        modalChoferCantidad.value = maxProducto;

        // Generar atajos de un toque para este producto específico
        modalChoferAtajos.innerHTML = '';

        if (maxProducto > 0) {
            const btnTodos = document.createElement('button');
            btnTodos.type = 'button';
            btnTodos.className = 'btn btn-sm btn-outline-success rounded-pill px-3 py-1';
            btnTodos.innerHTML = `<i class="bi bi-check-all me-1"></i>Recolectar Todos (${maxProducto})`;
            btnTodos.addEventListener('click', () => {
                modalChoferCantidad.value = maxProducto;
                actualizarCalculosModalChofer();
            });
            modalChoferAtajos.appendChild(btnTodos);
        }

        if (maxProducto >= 24) {
            const btn24 = document.createElement('button');
            btn24.type = 'button';
            btn24.className = 'btn btn-sm btn-outline-primary rounded-pill px-3 py-1';
            btn24.innerHTML = `1 Caja (24)`;
            btn24.addEventListener('click', () => {
                modalChoferCantidad.value = 24;
                actualizarCalculosModalChofer();
            });
            modalChoferAtajos.appendChild(btn24);
        }

        if (maxProducto >= 12 && maxProducto !== 24) {
            const btn12 = document.createElement('button');
            btn12.type = 'button';
            btn12.className = 'btn btn-sm btn-outline-primary rounded-pill px-3 py-1';
            btn12.innerHTML = `12 botellas`;
            btn12.addEventListener('click', () => {
                modalChoferCantidad.value = 12;
                actualizarCalculosModalChofer();
            });
            modalChoferAtajos.appendChild(btn12);
        }

        const btnCero = document.createElement('button');
        btnCero.type = 'button';
        btnCero.className = 'btn btn-sm btn-outline-secondary rounded-pill px-3 py-1';
        btnCero.innerHTML = `0 (Ninguno)`;
        btnCero.addEventListener('click', () => {
            modalChoferCantidad.value = 0;
            actualizarCalculosModalChofer();
        });
        modalChoferAtajos.appendChild(btnCero);

        actualizarCalculosModalChofer();
    }

    modalChoferSelectEnvase.onchange = actualizarSeleccionEnvaseChofer;
    actualizarSeleccionEnvaseChofer();

    if (modalRetornoChoferInstance) {
        modalRetornoChoferInstance.show();
        setTimeout(() => {
            modalChoferCantidad.focus();
            modalChoferCantidad.select();
        }, 300);
    }
}

function actualizarCalculosModalChofer() {
    if (!clienteSeleccionadoData) return;

    let cant = parseInt(modalChoferCantidad.value, 10);
    if (isNaN(cant) || cant < 0) {
        cant = 0;
        modalChoferCantidad.value = 0;
    }

    const saldo = parseInt(clienteSeleccionadoData.saldoEnvases || 0);
    const resultante = saldo - cant;

    modalChoferCalcActual.textContent = saldo;
    modalChoferCalcRecolecta.textContent = '-' + cant;

    if (resultante <= 0) {
        modalChoferCalcSaldo.className = 'fw-bold text-success fs-5';
        modalChoferCalcSaldo.textContent = (resultante === 0 ? '0 (Al Día)' : `${resultante} (A favor)`);
    } else {
        modalChoferCalcSaldo.className = 'fw-bold text-primary fs-5';
        modalChoferCalcSaldo.textContent = resultante + ' adeudados';
    }
}

if (btnModalChoferMenos) {
    btnModalChoferMenos.addEventListener('click', () => {
        let v = parseInt(modalChoferCantidad.value, 10) || 0;
        if (v > 0) modalChoferCantidad.value = v - 1;
        actualizarCalculosModalChofer();
    });
}

if (btnModalChoferMas) {
    btnModalChoferMas.addEventListener('click', () => {
        let v = parseInt(modalChoferCantidad.value, 10) || 0;
        const maxVal = parseInt(modalChoferCantidad.max, 10) || parseInt(clienteSeleccionadoData.saldoEnvases || 0);
        if (v < maxVal) modalChoferCantidad.value = v + 1;
        actualizarCalculosModalChofer();
    });
}

if (modalChoferCantidad) {
    modalChoferCantidad.addEventListener('input', actualizarCalculosModalChofer);
}

if (btnModalRetornoChoferTrigger) {
    btnModalRetornoChoferTrigger.addEventListener('click', () => {
        if (!clienteSeleccionadoData) {
            alert('Por favor seleccione un cliente primero.');
            return;
        }
        abrirModalRetornoChofer();
    });
}

if (btnModalChoferConfirmar) {
    btnModalChoferConfirmar.addEventListener('click', () => {
        const cant = parseInt(modalChoferCantidad.value, 10) || 0;
        const prodId = modalChoferSelectEnvase ? modalChoferSelectEnvase.value : '';

        if (cant > 0 && prodId) {
            // Buscar si ya existe una fila de RECOLECCIÓN para este producto específico
            let filaExistente = null;
            tbody.querySelectorAll('.prod-row').forEach(tr => {
                const tipo = tr.querySelector('.prod-tipo').value;
                const sel = tr.querySelector('.prod-select');
                if (tipo === 'RECOLECCION' && sel && sel.value === prodId && !filaExistente) {
                    filaExistente = tr;
                }
            });

            if (filaExistente) {
                const inCant = filaExistente.querySelector('.prod-cantidad');
                const inPrec = filaExistente.querySelector('.prod-precio');
                inCant.value = cant;
                inPrec.value = '0.00';
                recalcRow(filaExistente);
            } else {
                agregarFila(prodId, cant, 'RECOLECCION', 0);
            }
        } else if (cant === 0 && prodId) {
            // Si la cantidad es 0 para este producto, remover su fila de recolección si existiera
            tbody.querySelectorAll('.prod-row').forEach(tr => {
                const tipo = tr.querySelector('.prod-tipo').value;
                const sel = tr.querySelector('.prod-select');
                if (tipo === 'RECOLECCION' && sel && sel.value === prodId) {
                    tr.remove();
                }
            });
            if (!tbody.querySelector('.prod-row')) emptyRow.style.display = '';
        }

        actualizarTotal();
        actualizarBotonSubmit();
        actualizarSaldosProyectadosChofer();

        if (modalRetornoChoferInstance) {
            modalRetornoChoferInstance.hide();
        }
    });
}

function actualizarSaldosProyectadosChofer() {
    const txtDevueltos = document.getElementById('ci-envases-devueltos-txt');
    const txtProyectado = document.getElementById('ci-saldo-proyectado-txt');
    if (!txtDevueltos || !txtProyectado) return;

    let recolectados = 0;
    tbody.querySelectorAll('.prod-row').forEach(tr => {
        const tipo = tr.querySelector('.prod-tipo').value;
        const cant = parseInt(tr.querySelector('.prod-cantidad').value, 10) || 0;
        if (tipo === 'RECOLECCION') {
            recolectados += cant;
        }
    });

    txtDevueltos.textContent = recolectados + ' envases';

    if (clienteSeleccionadoData) {
        const saldo = parseInt(clienteSeleccionadoData.saldoEnvases || 0);
        const nuevo = saldo - recolectados;
        if (nuevo <= 0) {
            txtProyectado.textContent = nuevo === 0 ? '0 (Al Día)' : `${nuevo} (A favor)`;
            txtProyectado.className = 'text-success fw-bold';
        } else {
            txtProyectado.textContent = nuevo + ' adeudados';
            txtProyectado.className = 'text-primary fw-bold';
        }
    } else {
        txtProyectado.textContent = '0';
        txtProyectado.className = 'text-muted';
    }
}

function actualizarBotonSubmit() {
    const tieneCliente  = !!idHidden.value;
    const tieneProducto = tbody.querySelectorAll('.prod-row').length > 0;
    const btn = document.getElementById('btn-submit');
    btn.disabled = !(tieneCliente && tieneProducto);
}

// Al crédito no se cobra dinero en la entrega: la deuda queda en el saldo del cliente
function esCredito() {
    const metodo = (document.getElementById('metodo_pago').value || '').toLowerCase();
    return metodo.startsWith('cr');
}
document.getElementById('metodo_pago').addEventListener('change', () => {
    const mc = document.getElementById('monto_cobrado');
    mc.readOnly = esCredito();
    mc.dataset.autoFilled = 'true';
    actualizarTotal();
});

// Monto cobrado editado manualmente → desactivar auto-fill
document.getElementById('monto_cobrado').addEventListener('input', function() {
    this.dataset.autoFilled = 'false';
});

// Botón agregar fila
document.getElementById('btn-add-row').addEventListener('click', () => agregarFila());

/* ==========================================================
   VALIDACIÓN ANTES DE ENVIAR
   ========================================================== */
document.getElementById('form-entrega').addEventListener('submit', e => {
    if (!idHidden.value) {
        e.preventDefault();
        searchInput.focus();
        searchInput.style.borderColor = '#ef4444';
        return;
    }
    const filas = tbody.querySelectorAll('.prod-row');
    if (!filas.length) {
        e.preventDefault();
        document.getElementById('btn-add-row').click();
        return;
    }
    // Validar que cada fila tenga producto seleccionado
    let valid = true;
    filas.forEach(tr => {
        const sel = tr.querySelector('.prod-select');
        if (!sel.value) {
            sel.style.borderColor = '#ef4444';
            valid = false;
        }
    });
    if (!valid) e.preventDefault();
});
