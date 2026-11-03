/* =============================================================================
   ventas_nueva.js - Formulario de Nueva Venta / Recolección (templates/ventas/nueva.html)
   Movido desde la plantilla para mantener HTML y JavaScript separados.
   Nota: los precios que se muestran son informativos; el servidor SIEMPRE
   recalcula con los precios del catálogo.
   ============================================================================= */

document.addEventListener('DOMContentLoaded', () => {
    'use strict';

    const selectCliente = document.getElementById('id_cliente');
    const panelCliente = document.getElementById('panelCliente');
    const panelClienteVacio = document.getElementById('panelClienteVacio');
    const cliSaldoEnvases = document.getElementById('cliSaldoEnvases');
    const cliLimiteEnvases = document.getElementById('cliLimiteEnvases');
    const cliSaldoDinero = document.getElementById('cliSaldoDinero');
    const cliBadgeStatus = document.getElementById('cliBadgeStatus');
    const cliEnvasesDevueltosTxt = document.getElementById('cliEnvasesDevueltosTxt');
    const cliSaldoProyectadoTxt = document.getElementById('cliSaldoProyectadoTxt');
    const btnAbrirModalRetorno = document.getElementById('btnAbrirModalRetorno');

    const filasDetalle = document.getElementById('filasDetalle');
    const templateFila = document.getElementById('templateFila');
    const mensajeSinFilas = document.getElementById('mensajeSinFilas');
    const contenedorTablaDetalles = document.getElementById('contenedorTablaDetalles');
    const btnAgregarLinea = document.getElementById('btnAgregarLinea');
    const btnAgregarPrimerLinea = document.getElementById('btnAgregarPrimerLinea');

    const txtSubtotal = document.getElementById('txtSubtotal');
    const txtIva = document.getElementById('txtIva');
    const txtTotal = document.getElementById('txtTotal');
    const resumenEntregados = document.getElementById('resumenEntregados');
    const resumenRecolectados = document.getElementById('resumenRecolectados');
    const resumenNetoEnvases = document.getElementById('resumenNetoEnvases');

    // Elementos del Modal de Retorno de Envases
    const modalRetornoElement = document.getElementById('modalRetornoEnvases');
    let modalRetornoInstance = null;
    if (modalRetornoElement && window.bootstrap) {
        modalRetornoInstance = bootstrap.Modal.getOrCreateInstance(modalRetornoElement);
    }
    const modalCliNombre = document.getElementById('modalCliNombre');
    const modalCliSaldoActual = document.getElementById('modalCliSaldoActual');
    const modalCliLimite = document.getElementById('modalCliLimite');
    const modalCliBadgeEnvases = document.getElementById('modalCliBadgeEnvases');
    const modalAlertaExceso = document.getElementById('modalAlertaExceso');
    const modalSelectEnvase = document.getElementById('modalSelectEnvase');
    const modalCantidadRetorno = document.getElementById('modalCantidadRetorno');
    const modalBotonesAtajos = document.getElementById('modalBotonesAtajos');
    const modalCalcDeudaActual = document.getElementById('modalCalcDeudaActual');
    const modalCalcDevolucion = document.getElementById('modalCalcDevolucion');
    const modalCalcSaldoResultante = document.getElementById('modalCalcSaldoResultante');
    const btnModalMenos = document.getElementById('btnModalMenos');
    const btnModalMas = document.getElementById('btnModalMas');
    const btnConfirmarRetorno = document.getElementById('btnConfirmarRetorno');

    let clienteActual = null;

    // -------------------------------------------------------------------------
    // 1. GESTIÓN DE CLIENTE Y SALTO AUTOMÁTICO DE MODAL DE ENVASES
    // -------------------------------------------------------------------------
    selectCliente.addEventListener('change', () => {
        const opt = selectCliente.options[selectCliente.selectedIndex];
        if (!opt || !opt.value) {
            clienteActual = null;
            panelCliente.classList.add('d-none');
            panelClienteVacio.classList.remove('d-none');
            recalcularTotales();
            return;
        }

        // Consultar API en tiempo real
        fetch(`/ventas/api/clientes/${opt.value}`)
            .then(res => res.json())
            .then(res => {
                if (res.ok) {
                    clienteActual = res.data;
                    actualizarVistaCliente(clienteActual);

                    // SALTO AUTOMÁTICO: Si el cliente debe envases, salta la opción al instante
                    if (clienteActual.saldo_envases > 0) {
                        setTimeout(() => {
                            abrirModalRetorno(clienteActual.saldo_envases);
                        }, 200);
                    }
                }
            })
            .catch(() => {
                panelCliente.classList.add('d-none');
                panelClienteVacio.classList.remove('d-none');
            });
    });

    function actualizarVistaCliente(data) {
        cliSaldoEnvases.textContent = data.saldo_envases;
        cliLimiteEnvases.textContent = data.limite_credito_envases || '∞';
        cliSaldoDinero.textContent = 'C$ ' + Number(data.saldo_dinero).toFixed(2);

        if (data.saldo_envases > 20) {
            cliBadgeStatus.className = 'badge bg-danger';
            cliBadgeStatus.textContent = 'Alto Saldo';
        } else if (data.saldo_envases > 10) {
            cliBadgeStatus.className = 'badge bg-warning text-dark';
            cliBadgeStatus.textContent = 'Moderado';
        } else {
            cliBadgeStatus.className = 'badge bg-success';
            cliBadgeStatus.textContent = 'Al Día';
        }

        panelClienteVacio.classList.add('d-none');
        panelCliente.classList.remove('d-none');

        recalcularTotales();
    }

    // -------------------------------------------------------------------------
    // 2. MODAL INTERACTIVO DE RETORNO DE ENVASES
    // -------------------------------------------------------------------------
    function abrirModalRetorno(cantSugerida = null) {
        if (!clienteActual) {
            alert('Por favor seleccione un cliente primero.');
            selectCliente.focus();
            return;
        }

        modalCliNombre.textContent = clienteActual.nombre_comercial;
        modalCliSaldoActual.textContent = clienteActual.saldo_envases;
        modalCliLimite.textContent = clienteActual.limite_credito_envases ? (clienteActual.limite_credito_envases + ' máx') : 'Sin límite';

        modalCliBadgeEnvases.textContent = clienteActual.saldo_envases + ' Pendientes';
        if (clienteActual.saldo_envases > 20) {
            modalCliBadgeEnvases.className = 'badge bg-danger px-2 py-1';
        } else if (clienteActual.saldo_envases > 10) {
            modalCliBadgeEnvases.className = 'badge bg-warning text-dark px-2 py-1';
        } else {
            modalCliBadgeEnvases.className = 'badge bg-info text-dark px-2 py-1';
        }

        // Alerta de superación de límite
        if (clienteActual.limite_credito_envases > 0 && clienteActual.saldo_envases > clienteActual.limite_credito_envases) {
            modalAlertaExceso.classList.remove('d-none');
        } else {
            modalAlertaExceso.classList.add('d-none');
        }

        // 1. Poblar el select ÚNICAMENTE con los envases que debe este cliente
        modalSelectEnvase.innerHTML = '';
        const pendientes = clienteActual.envases_pendientes || [];

        if (pendientes.length > 0) {
            pendientes.forEach((item, idx) => {
                const opt = document.createElement('option');
                opt.value = item.id_producto;
                opt.dataset.nombre = item.nombre;
                opt.dataset.codigo = item.codigo;
                opt.dataset.max = item.cantidad_pendiente;
                opt.textContent = `${item.codigo} - ${item.nombre} (Debe: ${item.cantidad_pendiente} unidades)`;
                if (idx === 0) opt.selected = true;
                modalSelectEnvase.appendChild(opt);
            });
        } else if (clienteActual.saldo_envases > 0) {
            const opt = document.createElement('option');
            opt.value = '';
            opt.dataset.max = clienteActual.saldo_envases;
            opt.textContent = `Envase Retornable (${clienteActual.saldo_envases} pendientes)`;
            modalSelectEnvase.appendChild(opt);
        } else {
            const opt = document.createElement('option');
            opt.value = '';
            opt.dataset.max = 0;
            opt.textContent = 'Este cliente no tiene envases pendientes';
            modalSelectEnvase.appendChild(opt);
        }

        // 2. Función para actualizar botones y límites según el envase seleccionado
        function actualizarSeleccionEnvase() {
            const opt = modalSelectEnvase.options[modalSelectEnvase.selectedIndex];
            const maxProducto = opt && opt.dataset.max ? parseInt(opt.dataset.max, 10) : (clienteActual.saldo_envases || 0);

            modalCantidadRetorno.max = maxProducto;
            modalCantidadRetorno.value = maxProducto;

            // Generar botones de atajo dinámicos según la deuda de este envase específico
            modalBotonesAtajos.innerHTML = '';

            if (maxProducto > 0) {
                const btnTodos = document.createElement('button');
                btnTodos.type = 'button';
                btnTodos.className = 'btn btn-sm btn-outline-success rounded-pill px-2 py-1';
                btnTodos.innerHTML = `<i class="bi bi-check-all me-1"></i>Devolver Todos (${maxProducto})`;
                btnTodos.addEventListener('click', () => {
                    modalCantidadRetorno.value = maxProducto;
                    actualizarCalculosModal();
                });
                modalBotonesAtajos.appendChild(btnTodos);
            }

            if (maxProducto >= 24) {
                const btn24 = document.createElement('button');
                btn24.type = 'button';
                btn24.className = 'btn btn-sm btn-outline-primary rounded-pill px-2 py-1';
                btn24.innerHTML = `1 Caja (24)`;
                btn24.addEventListener('click', () => {
                    modalCantidadRetorno.value = 24;
                    actualizarCalculosModal();
                });
                modalBotonesAtajos.appendChild(btn24);
            }

            if (maxProducto >= 12 && maxProducto !== 24) {
                const btn12 = document.createElement('button');
                btn12.type = 'button';
                btn12.className = 'btn btn-sm btn-outline-primary rounded-pill px-2 py-1';
                btn12.innerHTML = `12 botellas`;
                btn12.addEventListener('click', () => {
                    modalCantidadRetorno.value = 12;
                    actualizarCalculosModal();
                });
                modalBotonesAtajos.appendChild(btn12);
            }

            const btnCero = document.createElement('button');
            btnCero.type = 'button';
            btnCero.className = 'btn btn-sm btn-outline-secondary rounded-pill px-2 py-1';
            btnCero.innerHTML = `0 (Ninguno)`;
            btnCero.addEventListener('click', () => {
                modalCantidadRetorno.value = 0;
                actualizarCalculosModal();
            });
            modalBotonesAtajos.appendChild(btnCero);

            actualizarCalculosModal();
        }

        modalSelectEnvase.onchange = actualizarSeleccionEnvase;
        actualizarSeleccionEnvase();

        if (modalRetornoInstance) {
            modalRetornoInstance.show();
            setTimeout(() => {
                modalCantidadRetorno.focus();
                modalCantidadRetorno.select();
            }, 300);
        }
    }

    function actualizarCalculosModal() {
        if (!clienteActual) return;

        let cant = parseInt(modalCantidadRetorno.value, 10);
        if (isNaN(cant) || cant < 0) {
            cant = 0;
            modalCantidadRetorno.value = 0;
        }

        const saldo = clienteActual.saldo_envases;
        const resultante = saldo - cant;

        modalCalcDeudaActual.textContent = saldo;
        modalCalcDevolucion.textContent = '-' + cant;

        if (resultante <= 0) {
            modalCalcSaldoResultante.className = 'fw-bold text-success fs-5';
            modalCalcSaldoResultante.textContent = (resultante === 0 ? '0 (Al Día)' : `${resultante} (A favor)`);
        } else {
            modalCalcSaldoResultante.className = 'fw-bold text-primary fs-5';
            modalCalcSaldoResultante.textContent = resultante + ' adeudados';
        }
    }

    // Botones de + y - en el modal
    if (btnModalMenos) {
        btnModalMenos.addEventListener('click', () => {
            let v = parseInt(modalCantidadRetorno.value, 10) || 0;
            if (v > 0) modalCantidadRetorno.value = v - 1;
            actualizarCalculosModal();
        });
    }

    if (btnModalMas) {
        btnModalMas.addEventListener('click', () => {
            let v = parseInt(modalCantidadRetorno.value, 10) || 0;
            modalCantidadRetorno.value = v + 1;
            actualizarCalculosModal();
        });
    }

    if (modalCantidadRetorno) {
        modalCantidadRetorno.addEventListener('input', () => {
            actualizarCalculosModal();
        });
    }

    // Botón para abrir el modal manualmente desde la tarjeta de cliente
    if (btnAbrirModalRetorno) {
        btnAbrirModalRetorno.addEventListener('click', () => {
            abrirModalRetorno();
        });
    }

    // Aplicar la devolución desde el modal
    if (btnConfirmarRetorno) {
        btnConfirmarRetorno.addEventListener('click', () => {
            const cant = parseInt(modalCantidadRetorno.value, 10) || 0;
            const idProdEnvase = modalSelectEnvase ? modalSelectEnvase.value : '';

            if (cant > 0 && idProdEnvase) {
                // 1. Buscar si ya existe una fila de RECOLECCIÓN para este producto específico
                let filaExistente = null;
                filasDetalle.querySelectorAll('.fila-producto').forEach(tr => {
                    const selOp = tr.querySelector('.select-operacion');
                    const selProd = tr.querySelector('.select-producto');
                    if (selOp && selOp.value === 'RECOLECCION' && selProd && selProd.value === idProdEnvase && !filaExistente) {
                        filaExistente = tr;
                    }
                });

                if (filaExistente) {
                    const inCant = filaExistente.querySelector('.input-cantidad');
                    inCant.value = cant;
                    actualizarFila(filaExistente);
                } else {
                    // Verificar si la primera fila está vacía y sin producto seleccionado
                    let filaAUsar = null;
                    const primeraFila = filasDetalle.querySelector('.fila-producto');
                    if (primeraFila) {
                        const selProdP = primeraFila.querySelector('.select-producto');
                        if (!selProdP.value) {
                            filaAUsar = primeraFila;
                        }
                    }

                    if (filaAUsar) {
                        const selProd = filaAUsar.querySelector('.select-producto');
                        const selOp = filaAUsar.querySelector('.select-operacion');
                        const inCant = filaAUsar.querySelector('.input-cantidad');
                        selProd.value = idProdEnvase;
                        selOp.value = 'RECOLECCION';
                        inCant.value = cant;
                        actualizarFila(filaAUsar);
                    } else {
                        agregarFila(idProdEnvase, 'RECOLECCION', cant);
                    }
                }
            } else if (cant === 0 && idProdEnvase) {
                // Si la cantidad es 0 para este producto, quitar su fila de recolección si existiera
                filasDetalle.querySelectorAll('.fila-producto').forEach(tr => {
                    const selOp = tr.querySelector('.select-operacion');
                    const selProd = tr.querySelector('.select-producto');
                    if (selOp && selOp.value === 'RECOLECCION' && selProd && selProd.value === idProdEnvase) {
                        tr.remove();
                    }
                });
                verificarTablaVacia();
            }

            recalcularTotales();

            if (modalRetornoInstance) {
                modalRetornoInstance.hide();
            }
        });
    }

    // -------------------------------------------------------------------------
    // 3. AGREGAR / ELIMINAR FILAS
    // -------------------------------------------------------------------------
    function agregarFila(prodId = '', tipoOp = 'ENTREGA', cant = 1) {
        const clon = templateFila.content.cloneNode(true);
        const tr = clon.querySelector('tr');

        // Eventos en los inputs de la fila
        const selProd = tr.querySelector('.select-producto');
        const selOp = tr.querySelector('.select-operacion');
        const inCant = tr.querySelector('.input-cantidad');
        const btnEliminar = tr.querySelector('.btn-eliminar-fila');

        selProd.addEventListener('change', () => actualizarFila(tr));
        selOp.addEventListener('change', () => actualizarFila(tr));

        // CORRECCIÓN QA: Validación estricta de cantidad — solo enteros positivos
        inCant.addEventListener('input', () => {
            sanitizarCantidad(inCant);
            actualizarFila(tr);
        });
        inCant.addEventListener('keydown', (e) => {
            // Bloquear: punto, coma, 'e', 'E', signo '+', signo '-'
            if (['.', ',', 'e', 'E', '+', '-'].includes(e.key)) {
                e.preventDefault();
            }
        });

        btnEliminar.addEventListener('click', () => {
            tr.remove();
            verificarTablaVacia();
            recalcularTotales();
        });

        if (prodId) {
            selProd.value = prodId;
        }
        if (tipoOp) {
            selOp.value = tipoOp;
        }
        if (cant) {
            inCant.value = cant;
        }

        filasDetalle.appendChild(tr);
        verificarTablaVacia();

        if (prodId || tipoOp !== 'ENTREGA') {
            actualizarFila(tr);
        }

        return tr;
    }

    /**
     * Sanitiza el input de cantidad para garantizar que siempre sea
     * un entero positivo >= 1. Elimina caracteres no numéricos y
     * evita valores negativos o cero.
     */
    function sanitizarCantidad(input) {
        let val = input.value.replace(/[^0-9]/g, '');
        let num = parseInt(val, 10);
        if (isNaN(num) || num < 1) {
            num = 1;
        }
        if (num > 99999) {
            num = 99999;
        }
        input.value = num;
        if (num >= 1) {
            input.classList.remove('is-invalid');
            input.classList.add('is-valid');
        }
    }

    function verificarTablaVacia() {
        if (filasDetalle.children.length === 0) {
            mensajeSinFilas.classList.remove('d-none');
            if (contenedorTablaDetalles) contenedorTablaDetalles.classList.add('d-none');
        } else {
            mensajeSinFilas.classList.add('d-none');
            if (contenedorTablaDetalles) contenedorTablaDetalles.classList.remove('d-none');
        }
    }

    if (btnAgregarLinea) btnAgregarLinea.addEventListener('click', () => agregarFila());
    if (btnAgregarPrimerLinea) btnAgregarPrimerLinea.addEventListener('click', () => agregarFila());

    // -------------------------------------------------------------------------
    // 4. ACTUALIZAR FILA Y RECALCULAR TOTALES
    // -------------------------------------------------------------------------
    function actualizarFila(tr) {
        const selProd = tr.querySelector('.select-producto');
        const selOp = tr.querySelector('.select-operacion');
        const inCant = tr.querySelector('.input-cantidad');
        const inPrecio = tr.querySelector('.input-precio-unitario');
        const txtPrecio = tr.querySelector('.txt-precio-unitario');
        const txtSub = tr.querySelector('.txt-subtotal');
        const badgeStock = tr.querySelector('.badge-stock-info');

        const opt = selProd.options[selProd.selectedIndex];
        if (!opt || !opt.value) {
            inPrecio.value = '0.00';
            txtPrecio.textContent = 'C$ 0.00';
            txtSub.textContent = 'C$ 0.00';
            badgeStock.textContent = '';
            recalcularTotales();
            return;
        }

        const precioBase = parseFloat(opt.getAttribute('data-precio') || 0);
        const stock = parseInt(opt.getAttribute('data-stock') || 0);
        const esRetornable = opt.getAttribute('data-retornable') === '1';
        const categoria = opt.getAttribute('data-categoria') || '';
        const tipoOp = selOp.value;
        const rawCant = parseInt(inCant.value, 10);
        const cantidad = isNaN(rawCant) || rawCant < 1 ? 1 : rawCant;

        // Feedback de stock
        if (tipoOp === 'ENTREGA') {
            if (cantidad > stock) {
                badgeStock.innerHTML = `<span class="text-danger fw-bold"><i class="bi bi-exclamation-triangle me-1"></i>Stock insuficiente (Disponible: ${stock})</span>`;
            } else {
                badgeStock.innerHTML = `<span class="text-muted">Stock disponible: ${stock}</span>`;
            }
        } else {
            badgeStock.innerHTML = `<span class="text-success fw-semibold"><i class="bi bi-arrow-down-left-circle me-1"></i>Devolución (Entra a bodega)</span>`;
        }

        // Lógica de Precios:
        // Si es recolección, precio = 0.
        // Si es envase puro en entrega como préstamo, precio = 0.
        let precioAplicado = precioBase;
        if (tipoOp === 'RECOLECCION' || categoria.includes('envase')) {
            precioAplicado = 0.0;
        }

        inPrecio.value = precioAplicado.toFixed(2);
        txtPrecio.textContent = 'C$ ' + precioAplicado.toFixed(2);

        const subtotal = cantidad * precioAplicado;
        txtSub.textContent = 'C$ ' + subtotal.toFixed(2);

        recalcularTotales();
    }

    function recalcularTotales() {
        let subtotalGeneral = 0.0;
        let totalEntregados = 0;
        let totalRecolectados = 0;

        const filas = filasDetalle.querySelectorAll('.fila-producto');
        filas.forEach(tr => {
            const selProd = tr.querySelector('.select-producto');
            const selOp = tr.querySelector('.select-operacion');
            const inCant = tr.querySelector('.input-cantidad');
            const inPrecio = tr.querySelector('.input-precio-unitario');

            const opt = selProd.options[selProd.selectedIndex];
            if (opt && opt.value) {
                const cant = parseInt(inCant.value) || 0;
                const prec = parseFloat(inPrecio.value) || 0;
                const esRetornable = opt.getAttribute('data-retornable') === '1' || (opt.getAttribute('data-categoria') || '').includes('envase');
                const tipo = selOp.value;

                subtotalGeneral += (cant * prec);

                if (esRetornable) {
                    if (tipo === 'ENTREGA') {
                        totalEntregados += cant;
                    } else if (tipo === 'RECOLECCION') {
                        totalRecolectados += cant;
                    }
                }
            }
        });

        const iva = subtotalGeneral * 0.15;
        const total = subtotalGeneral + iva;

        txtSubtotal.textContent = 'C$ ' + subtotalGeneral.toFixed(2);
        txtIva.textContent = 'C$ ' + iva.toFixed(2);
        txtTotal.textContent = 'C$ ' + total.toFixed(2);

        resumenEntregados.textContent = '+' + totalEntregados;
        resumenRecolectados.textContent = '-' + totalRecolectados;
        const neto = totalEntregados - totalRecolectados;
        resumenNetoEnvases.textContent = (neto >= 0 ? '+' : '') + neto + ' unidades';
        if (neto > 0) {
            resumenNetoEnvases.className = 'text-danger fw-bold';
        } else if (neto < 0) {
            resumenNetoEnvases.className = 'text-success fw-bold';
        } else {
            resumenNetoEnvases.className = 'text-muted fw-bold';
        }

        // Sincronizar proyección en la tarjeta de cliente
        if (clienteActual && cliEnvasesDevueltosTxt && cliSaldoProyectadoTxt) {
            const devueltos = totalRecolectados;
            const saldoOriginal = clienteActual.saldo_envases;
            const nuevoSaldo = saldoOriginal - devueltos;

            cliEnvasesDevueltosTxt.textContent = devueltos + ' envases';
            if (devueltos > 0) {
                cliEnvasesDevueltosTxt.className = 'text-success ms-1 fw-bold';
            } else {
                cliEnvasesDevueltosTxt.className = 'text-muted ms-1';
            }

            if (nuevoSaldo <= 0) {
                cliSaldoProyectadoTxt.textContent = nuevoSaldo === 0 ? '0 (Al Día)' : nuevoSaldo + ' (A favor)';
                cliSaldoProyectadoTxt.className = 'text-success fw-bold';
            } else {
                cliSaldoProyectadoTxt.textContent = nuevoSaldo + ' adeudados';
                cliSaldoProyectadoTxt.className = 'text-primary fw-bold';
            }
        }
    }

    // Inicializar vista con la tabla limpia y vacía
    verificarTablaVacia();
    recalcularTotales();

    // -------------------------------------------------------------------------
    // 5. VALIDACIÓN PRE-ENVÍO
    // -------------------------------------------------------------------------
    const formVenta = document.getElementById('formVenta');
    formVenta.addEventListener('submit', event => {
        let hayError = false;

        filasDetalle.querySelectorAll('.input-cantidad').forEach(input => {
            sanitizarCantidad(input);
            const val = parseInt(input.value, 10);
            if (isNaN(val) || val < 1) {
                input.classList.add('is-invalid');
                hayError = true;
            }
        });

        if (!formVenta.checkValidity() || filasDetalle.children.length === 0 || hayError) {
            event.preventDefault();
            event.stopPropagation();
            if (filasDetalle.children.length === 0) {
                alert('Debe agregar al menos un producto o envase a la transacción.');
            } else if (hayError) {
                alert('Verifique que todas las cantidades sean números enteros positivos (mínimo 1).');
            }
        }
        formVenta.classList.add('was-validated');
    });
});
