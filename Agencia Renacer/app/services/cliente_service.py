# =============================================================================
# app/services/cliente_service.py - Servicio de Gestión de Clientes
#
# PRINCIPIO S (SRP): Lógica de negocio para clientes y control de saldos/envases.
# PRINCIPIO D (DIP): Recibe el cursor/repositorio inyectado.
# =============================================================================

import logging
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional, List, Dict, Any
import pyodbc

from app.repositories.cliente_repo import ClienteRepository
from app.models.cliente import Cliente

logger = logging.getLogger(__name__)


class ClienteService:
    """Servicio con las reglas de negocio para la cartera de clientes y control de envases."""

    def __init__(self, cursor: pyodbc.Cursor):
        self._repo = ClienteRepository(cursor)

    # -------------------------------------------------------------------------
    # LECTURAS
    # -------------------------------------------------------------------------

    def listar_clientes(self, solo_activos: bool = True) -> List[Dict[str, Any]]:
        """
        Retorna la lista de clientes enriquecida con badges de estado de saldos:
        - Envases:
          * 0 a 10 envases: 'bajo' (Verde - bg-success)
          * 11 a 20 envases: 'medio' (Amarillo - bg-warning)
          * > 20 envases: 'alto' (Rojo - bg-danger)
        - Dinero:
          * Deuda activa si saldo_dinero > 0
        """
        clientes = self._repo.obtener_todos(solo_activos=solo_activos)
        for c in clientes:
            c['nombre'] = c.get('nombre_comercial', '')
            envases = c.get('saldo_envases', 0)
            if envases <= 10:
                c['nivel_envases'] = 'bajo'
                c['badge_envases'] = 'bg-success'
            elif envases <= 20:
                c['nivel_envases'] = 'medio'
                c['badge_envases'] = 'bg-warning text-dark'
            else:
                c['nivel_envases'] = 'alto'
                c['badge_envases'] = 'bg-danger'

            # Flag de límites excedidos
            lim_dinero = float(c.get('limite_credito_dinero', 0.0))
            saldo_dinero = float(c.get('saldo_dinero', 0.0))
            lim_envases = int(c.get('limite_credito_envases', 0))

            c['excede_limite_dinero'] = (lim_dinero > 0 and saldo_dinero > lim_dinero)
            c['excede_limite_envases'] = (lim_envases > 0 and envases > lim_envases)

        return clientes

    def obtener_cliente(self, id_cliente: int) -> Optional[Dict[str, Any]]:
        """Retorna la ficha de un cliente por su ID."""
        return self._repo.obtener_cliente_por_id(id_cliente)

    def obtener_detalle_completo(self, id_cliente: int) -> Dict[str, Any]:
        """
        Retorna la información completa del cliente junto con su historial
        de los últimos 10 movimientos (ventas y recolecciones de envases).
        """
        cliente = self._repo.obtener_cliente_por_id(id_cliente)
        if not cliente:
            raise ValueError(f"No se encontró el cliente con ID #{id_cliente}.")

        historial = self._repo.obtener_historial_movimientos_cliente(id_cliente, limite=10)
        pagos = self._repo.obtener_pagos_cliente(id_cliente, limite=10)

        # Determinar badges
        envases = cliente.get('saldo_envases', 0)
        if envases <= 10:
            cliente['badge_envases'] = 'bg-success'
        elif envases <= 20:
            cliente['badge_envases'] = 'bg-warning text-dark'
        else:
            cliente['badge_envases'] = 'bg-danger'

        return {
            'cliente': cliente,
            'historial': historial,
            'pagos': pagos,
        }

    def registrar_abono(
        self,
        id_cliente: int,
        id_usuario: int,
        monto,
        metodo_pago: str = 'Efectivo',
        observacion: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Registra un pago (abono) a la deuda del cliente:
        - El monto debe ser mayor que 0 y no mayor que la deuda actual.
        - Descuenta el saldo deudor y guarda el pago en Pago_Cliente
          (ambas cosas en la misma transacción).
        """
        try:
            monto = Decimal(str(monto)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        except (InvalidOperation, ValueError, TypeError):
            raise ValueError("El monto del abono no es un número válido.")
        if monto <= 0:
            raise ValueError("El monto del abono debe ser mayor que cero.")

        metodo = str(metodo_pago or 'Efectivo').strip()
        if metodo not in ('Efectivo', 'Transferencia'):
            raise ValueError("Método de pago no válido para un abono.")

        cliente = self._repo.obtener_cliente_por_id(id_cliente)
        if not cliente:
            raise ValueError(f"No se encontró el cliente #{id_cliente}.")

        deuda = Decimal(str(cliente.get('saldo_dinero', 0) or 0)).quantize(Decimal('0.01'))
        if deuda <= 0:
            raise ValueError(f"El cliente '{cliente['nombre_comercial']}' no tiene deuda pendiente.")
        if monto > deuda:
            raise ValueError(
                f"El abono (C$ {monto:,.2f}) es mayor que la deuda actual (C$ {deuda:,.2f})."
            )

        if not self._repo.descontar_saldo_dinero(id_cliente, monto):
            raise ValueError("La deuda del cliente cambió mientras se registraba el abono. Intente de nuevo.")

        id_pago = self._repo.registrar_pago(
            id_cliente=id_cliente,
            id_usuario=id_usuario,
            monto=monto,
            metodo_pago=metodo,
            observacion=(observacion or '').strip() or None,
        )
        logger.info(f"Abono #{id_pago} de C$ {monto:,.2f} registrado al cliente #{id_cliente}.")
        return {
            'id_pago': id_pago,
            'monto': float(monto),
            'saldo_restante': float(deuda - monto),
            'cliente': cliente['nombre_comercial'],
        }

    # -------------------------------------------------------------------------
    # ESCRITURAS Y VALIDACIONES
    # -------------------------------------------------------------------------

    def registrar_cliente(self, datos: Dict[str, Any]) -> int:
        """
        Registra un nuevo cliente validando:
        - Nombre comercial obligatorio (min 3 chars).
        - RUC/Cédula obligatorio y único en el sistema.
        - Límites de crédito no negativos.
        """
        nombre_comercial = str(datos.get('nombre_comercial', '')).strip()
        ruc_cedula = str(datos.get('ruc_cedula', '')).strip().upper()

        if len(nombre_comercial) < 3:
            raise ValueError("El nombre comercial debe tener al menos 3 caracteres.")

        if not ruc_cedula:
            raise ValueError("El número RUC o Cédula es obligatorio.")

        # Validar unicidad de RUC/Cédula
        existente = self._repo.obtener_cliente_por_ruc(ruc_cedula)
        if existente:
            raise ValueError(
                f"Ya existe un cliente registrado con el RUC/Cédula '{ruc_cedula}' "
                f"({existente['nombre_comercial']})."
            )

        try:
            limite_dinero = float(datos.get('limite_credito_dinero', 0.0))
            limite_envases = int(datos.get('limite_credito_envases', 0))
            saldo_dinero = float(datos.get('saldo_dinero', 0.0))
            saldo_envases = int(datos.get('saldo_envases', 0))
        except (ValueError, TypeError):
            raise ValueError("Los valores numéricos de límites y saldos no son válidos.")

        if limite_dinero < 0 or limite_envases < 0:
            raise ValueError("Los límites de crédito no pueden ser valores negativos.")

        datos_procesados = {
            'nombre_comercial': nombre_comercial,
            'nombre_contacto': datos.get('nombre_contacto', '').strip() or None,
            'ruc_cedula': ruc_cedula,
            'telefono': datos.get('telefono', '').strip() or None,
            'direccion': datos.get('direccion', '').strip() or None,
            'saldo_dinero': saldo_dinero,
            'saldo_envases': saldo_envases,
            'limite_credito_dinero': limite_dinero,
            'limite_credito_envases': limite_envases,
            'estado': True
        }

        return self._repo.crear_cliente(datos_procesados)

    def modificar_cliente(self, id_cliente: int, datos: Dict[str, Any]) -> bool:
        """
        Actualiza los datos del cliente validando unicidad de RUC y límites.
        """
        cliente_actual = self._repo.obtener_cliente_por_id(id_cliente)
        if not cliente_actual:
            raise ValueError(f"No se encontró el cliente #{id_cliente}.")

        nombre_comercial = str(datos.get('nombre_comercial', '')).strip()
        ruc_cedula = str(datos.get('ruc_cedula', '')).strip().upper()

        if len(nombre_comercial) < 3:
            raise ValueError("El nombre comercial no puede estar vacío.")

        if not ruc_cedula:
            raise ValueError("El RUC o Cédula es obligatorio.")

        # Validar unicidad excluyendo al propio cliente
        existente = self._repo.obtener_cliente_por_ruc(ruc_cedula, excluir_id=id_cliente)
        if existente:
            raise ValueError(f"Ya existe otro cliente con el RUC/Cédula '{ruc_cedula}'.")

        try:
            limite_dinero = float(datos.get('limite_credito_dinero', 0.0))
            limite_envases = int(datos.get('limite_credito_envases', 0))
            estado = bool(int(datos.get('estado', 1))) if isinstance(datos.get('estado'), (int, str)) else bool(datos.get('estado', True))
        except (ValueError, TypeError):
            raise ValueError("Los límites de crédito deben ser valores numéricos válidos.")

        if limite_dinero < 0 or limite_envases < 0:
            raise ValueError("Los límites de crédito no pueden ser negativos.")

        datos_procesados = {
            'nombre_comercial': nombre_comercial,
            'nombre_contacto': datos.get('nombre_contacto', '').strip() or None,
            'ruc_cedula': ruc_cedula,
            'telefono': datos.get('telefono', '').strip() or None,
            'direccion': datos.get('direccion', '').strip() or None,
            'limite_credito_dinero': limite_dinero,
            'limite_credito_envases': limite_envases,
            'estado': estado
        }

        return self._repo.actualizar_cliente(id_cliente, datos_procesados)

    def eliminar_cliente(self, id_cliente: int) -> bool:
        """
        Aplica borrado lógico verificando que el cliente NO tenga deudas pendientes:
        - Saldo de envases prestados == 0
        - Saldo de dinero a crédito == 0
        """
        cliente = self._repo.obtener_cliente_por_id(id_cliente)
        if not cliente:
            raise ValueError(f"No se encontró el cliente #{id_cliente}.")

        saldo_envases = cliente.get('saldo_envases', 0)
        saldo_dinero = float(cliente.get('saldo_dinero', 0.0))

        if saldo_envases > 0:
            raise ValueError(
                f"No se puede desactivar al cliente '{cliente['nombre_comercial']}' "
                f"porque tiene una deuda pendiente de {saldo_envases} envases retornables."
            )

        if saldo_dinero > 0:
            raise ValueError(
                f"No se puede desactivar al cliente '{cliente['nombre_comercial']}' "
                f"porque tiene un saldo deudor pendiente de C$ {saldo_dinero:,.2f}."
            )

        return self._repo.eliminar_cliente(id_cliente)

    def obtener_saldo_cliente(self, id_cliente: int) -> Dict[str, Any]:
        """Retorna el estado de saldos, créditos y envases pendientes específicos (para API/AJAX)."""
        cliente = self._repo.obtener_cliente_por_id(id_cliente)
        if not cliente:
            raise ValueError(f"Cliente #{id_cliente} no encontrado.")

        envases_pendientes = self._repo.obtener_envases_pendientes_por_producto(id_cliente)

        return {
            'id_cliente': cliente['id_cliente'],
            'nombre_comercial': cliente['nombre_comercial'],
            'ruc_cedula': cliente['ruc_cedula'],
            'saldo_dinero': float(cliente['saldo_dinero']),
            'saldo_envases': int(cliente['saldo_envases']),
            'limite_credito_dinero': float(cliente['limite_credito_dinero']),
            'limite_credito_envases': int(cliente['limite_credito_envases']),
            'tiene_deuda_envases': int(cliente['saldo_envases']) > 0,
            'tiene_deuda_dinero': float(cliente['saldo_dinero']) > 0,
            'envases_pendientes': envases_pendientes,
            'estado': bool(cliente['estado'])
        }
