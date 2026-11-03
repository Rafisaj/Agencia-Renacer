# =============================================================================
# app/services/ruta_service.py - Servicio de Rutas del Chofer (FASE 7)
#
# PRINCIPIO S (SRP): Orquesta la lógica de negocio del módulo del Chofer.
# PRINCIPIO D (DIP): Recibe el cursor pyodbc inyectado desde la capa de rutas.
#
# REGLA DE ORO: Este servicio NO reimplementa lógica de inventario.
#               Consume VentaService.procesar_venta() para mantener integridad
#               transaccional de stock, kardex y saldos de envases.
# =============================================================================

import logging
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional, List, Dict, Any
import pyodbc

from app.repositories.ruta_repo import RutaRepository
from app.repositories.dashboard_chofer_repo import DashboardChoferRepository
from app.repositories.cliente_repo import ClienteRepository
from app.services.venta_service import VentaService, LineaVenta

logger = logging.getLogger(__name__)


@dataclass
class ResultadoEntrega:
    """DTO con el resultado de procesar una entrega en campo."""
    id_detalle_ruta: int
    id_movimiento: int
    numero_factura: str
    total: float
    envases_entregados: int
    envases_recolectados: int


class RutaService:
    """
    Servicio de Rutas del Chofer.
    Coordina la apertura, registro de entregas y cierre de la ruta diaria,
    delegando SIEMPRE la lógica de inventario a VentaService.
    """

    def __init__(self, cursor: pyodbc.Cursor):
        self._cursor = cursor
        self._ruta_repo = RutaRepository(cursor)
        self._dash_repo = DashboardChoferRepository(cursor)
        self._cli_repo  = ClienteRepository(cursor)
        self._venta_svc = VentaService(cursor)

    # -------------------------------------------------------------------------
    # GESTIÓN DE RUTA
    # -------------------------------------------------------------------------

    def iniciar_ruta(self, id_chofer: int, id_vehiculo: int) -> int:
        """
        Valida que no haya ruta ACTIVA para hoy y crea una nueva.

        Raises:
            ValueError: Si ya existe una ruta activa para este chofer hoy.
        """
        hoy = date.today()
        ruta_existente = self._ruta_repo.obtener_ruta_activa(id_chofer, hoy)
        if ruta_existente:
            raise ValueError(
                f"Ya existe una ruta activa para hoy (ID #{ruta_existente['id_ruta']}). "
                "Debes cerrar la ruta actual antes de iniciar una nueva."
            )

        id_ruta = self._ruta_repo.iniciar_ruta(id_chofer, id_vehiculo, hoy)
        logger.info(f"Ruta #{id_ruta} iniciada por chofer #{id_chofer}.")
        return id_ruta

    def obtener_ruta_activa_hoy(self, id_chofer: int) -> Optional[Dict[str, Any]]:
        """Retorna la ruta activa del chofer para hoy, o None."""
        return self._ruta_repo.obtener_ruta_activa(id_chofer, date.today())

    def obtener_historial(self, id_chofer: int) -> List[Dict[str, Any]]:
        """Retorna el historial de rutas del chofer (solo las propias)."""
        return self._ruta_repo.obtener_historial_rutas_chofer(id_chofer)

    def obtener_entregas_de_ruta(self, id_ruta: int, id_chofer: int) -> List[Dict[str, Any]]:
        """Retorna las entregas de una ruta verificando que pertenece al chofer."""
        return self._ruta_repo.obtener_entregas_de_ruta(id_ruta, id_chofer)

    # -------------------------------------------------------------------------
    # REGISTRO DE ENTREGA EN CAMPO — CRÍTICO
    # -------------------------------------------------------------------------

    def registrar_entrega(
        self,
        id_chofer: int,
        id_cliente: int,
        id_vehiculo: Optional[int],
        lineas: List[LineaVenta],
        metodo_pago: str,
        monto_cobrado: float,
        observacion: Optional[str] = None
    ) -> ResultadoEntrega:
        """
        Registra una entrega/recolección en campo. Flujo:

        1. Valida que existe ruta activa hoy para este chofer.
        2. Delega la transacción de inventario a VentaService.procesar_venta()
           → asegura integridad: stock, kardex, saldos de envases, factura.
        3. Registra el Detalle_Ruta vinculando el movimiento a la ruta.

        Raises:
            ValueError: Si no hay ruta activa, cliente inactivo, stock insuficiente, etc.
        """
        # 1. Verificar ruta activa
        hoy = date.today()
        ruta = self._ruta_repo.obtener_ruta_activa(id_chofer, hoy)
        if not ruta:
            raise ValueError(
                "No hay ruta activa para hoy. Debes iniciar tu ruta antes de registrar entregas."
            )

        # 2. Delegación transaccional a VentaService (integridad de inventario garantizada)
        resultado_venta = self._venta_svc.procesar_venta(
            id_cliente=id_cliente,
            id_usuario=id_chofer,
            id_vehiculo=id_vehiculo or ruta.get('id_vehiculo'),
            lineas=lineas,
            metodo_pago=metodo_pago,
            observacion=observacion or f"Entrega en campo - Ruta #{ruta['id_ruta']}"
        )

        # 2.b Validar el monto cobrado contra el total REAL de la factura
        if monto_cobrado is None or monto_cobrado < 0:
            raise ValueError("El monto cobrado no puede ser negativo.")
        if str(metodo_pago).strip().lower() in ('crédito', 'credito'):
            # Al crédito no se recibe dinero: la deuda queda en el saldo del cliente
            monto_cobrado = 0.0
        if round(monto_cobrado, 2) > round(resultado_venta.total, 2):
            raise ValueError(
                f"El monto cobrado (C$ {monto_cobrado:,.2f}) no puede ser mayor que el total "
                f"de la entrega (C$ {resultado_venta.total:,.2f})."
            )

        # 3. Registrar entrega en Detalle_Ruta
        id_detalle = self._ruta_repo.registrar_entrega_en_ruta(
            id_ruta=ruta['id_ruta'],
            id_movimiento=resultado_venta.id_movimiento,
            id_cliente=id_cliente,
            monto_cobrado=monto_cobrado
        )

        logger.info(
            f"Entrega #{id_detalle} registrada en ruta #{ruta['id_ruta']} "
            f"por chofer #{id_chofer}. Movimiento #{resultado_venta.id_movimiento}."
        )

        return ResultadoEntrega(
            id_detalle_ruta=id_detalle,
            id_movimiento=resultado_venta.id_movimiento,
            numero_factura=resultado_venta.numero_factura,
            total=resultado_venta.total,
            envases_entregados=resultado_venta.envases_entregados,
            envases_recolectados=resultado_venta.envases_recolectados,
        )

    # -------------------------------------------------------------------------
    # CIERRE DE RUTA
    # -------------------------------------------------------------------------

    def cerrar_ruta_del_dia(self, id_chofer: int) -> Dict[str, Any]:
        """
        Cierra la ruta activa del día:
        1. Verifica ruta activa.
        2. Calcula totales reales desde Detalle_Ruta.
        3. Actualiza Ruta_Diaria a estado CERRADA.

        Raises:
            ValueError: Si no hay ruta activa para cerrar.
        """
        hoy = date.today()
        ruta = self._ruta_repo.obtener_ruta_activa(id_chofer, hoy)
        if not ruta:
            raise ValueError("No hay ruta activa hoy para cerrar.")

        id_ruta = ruta['id_ruta']

        # Calcular totales reales desde los detalles registrados
        entregas = self._ruta_repo.obtener_entregas_de_ruta(id_ruta, id_chofer)
        total_entregas   = len(entregas)
        total_recaudado  = sum(float(e.get('monto_cobrado', 0)) for e in entregas)

        # Total envases recolectados: sumar RECOLECCION de los movimientos
        total_envases = self._calcular_envases_recolectados(id_ruta, id_chofer)

        exito = self._ruta_repo.cerrar_ruta(
            id_ruta=id_ruta,
            total_entregas=total_entregas,
            total_recaudado=total_recaudado,
            total_envases_recogidos=total_envases
        )

        if not exito:
            raise ValueError(f"No se pudo cerrar la ruta #{id_ruta}.")

        logger.info(
            f"Ruta #{id_ruta} cerrada. Entregas: {total_entregas}, "
            f"Recaudado: C$ {total_recaudado:,.2f}, Envases: {total_envases}."
        )

        return {
            'id_ruta':          id_ruta,
            'total_entregas':   total_entregas,
            'total_recaudado':  total_recaudado,
            'total_envases':    total_envases,
        }

    def _calcular_envases_recolectados(self, id_ruta: int, id_chofer: int) -> int:
        """Calcula los envases recolectados en la ruta consultando los Detalle_Movimiento."""
        sql = """
            SELECT ISNULL(SUM(dm.cantidad), 0)
            FROM Detalle_Ruta dr
            INNER JOIN Ruta_Diaria rd ON dr.id_ruta = rd.id_ruta
            INNER JOIN Detalle_Movimiento dm ON dr.id_movimiento = dm.id_movimiento
            WHERE dr.id_ruta = ?
              AND rd.id_chofer = ?
              AND dm.tipo_operacion = 'RECOLECCION'
        """
        self._cursor.execute(sql, (id_ruta, id_chofer))
        row = self._cursor.fetchone()
        return int(row[0]) if row else 0

    # -------------------------------------------------------------------------
    # DASHBOARD
    # -------------------------------------------------------------------------

    def obtener_datos_dashboard(self, id_chofer: int) -> Dict[str, Any]:
        """Retorna todas las métricas y datos de contexto para el dashboard del chofer."""
        hoy = date.today()
        return {
            'metricas_hoy':  self._dash_repo.obtener_metricas_dia(id_chofer, hoy),
            'vehiculo':      self._dash_repo.obtener_vehiculo_asignado(id_chofer),
            'resumen_semana': self._dash_repo.obtener_resumen_semana(id_chofer),
            'ruta_activa':   self._ruta_repo.obtener_ruta_activa(id_chofer, hoy),
            'fecha_hoy':     hoy.strftime('%A, %d de %B de %Y').capitalize(),
        }
