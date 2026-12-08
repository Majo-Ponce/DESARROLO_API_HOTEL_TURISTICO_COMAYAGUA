"""Endpoints de informes y supervisión global de administración."""
import csv
import io
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from database import respaldar_base_datos
from repositorios.reporte_repository import ReporteRepository
from repositorios.reserva_repository import ReservaRepository
from seguridad import administrador_actual

router = APIRouter(prefix="/reportes", tags=["Reportes"])
repo = ReporteRepository()
repo_reservas = ReservaRepository()


@router.get("/panel", dependencies=[Depends(administrador_actual)])
def obtener_panel():
    """Todo lo que muestra la portada del administrador en una sola consulta."""
    hoy = date.today().isoformat()
    return {
        **repo.indicadores_del_dia(hoy),
        "ingresos_estimados": repo.resumen()["ingresos_confirmados_estimados"],
        "reservas_recientes": repo_reservas.listar_detalle(limite=8),
        "actividad_hoy": repo_reservas.movimientos_del_dia(hoy),
        "fecha": hoy,
    }


@router.get("/resumen", dependencies=[Depends(administrador_actual)])
def obtener_resumen():
    """Devuelve métricas agregadas solo a administradores."""
    return repo.resumen()


@router.get("/ocupacion-mensual", dependencies=[Depends(administrador_actual)])
def obtener_ocupacion_mensual(meses: int = Query(default=12, ge=1, le=36)):
    """Porcentaje de ocupación de habitaciones mes a mes."""
    return repo.ocupacion_mensual(meses)


def _rango_reportes(desde: date | None, hasta: date | None) -> tuple[str, str]:
    final = hasta or date.today()
    inicio = desde or final.replace(day=1)
    if inicio > final:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="La fecha inicial debe ser anterior a la final.")
    if (final - inicio).days > 3660:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="El rango máximo de reporte es de 10 años.")
    return inicio.isoformat(), final.isoformat()


@router.get("/operativo", dependencies=[Depends(administrador_actual)])
def obtener_reporte_operativo(desde: date | None = None, hasta: date | None = None):
    inicio, final = _rango_reportes(desde, hasta)
    return repo.reporte_operativo(inicio, final)


@router.get("/operativo/csv", dependencies=[Depends(administrador_actual)])
def exportar_reporte_operativo(desde: date | None = None, hasta: date | None = None):
    inicio, final = _rango_reportes(desde, hasta)
    reporte = repo.reporte_operativo(inicio, final)
    buffer = io.StringIO()
    # Excel en configuraciÃ³n regional espaÃ±ola suele usar punto y coma como separador.
    buffer.write("sep=;\r\n")
    escritor = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    escritor.writerow(["Hotel Real de Nueva Valladolid · Reporte operativo", inicio, final])
    escritor.writerow([])
    escritor.writerow(["Ocupación", "Noches ocupadas", reporte["ocupacion"]["noches_ocupadas"]])
    escritor.writerow(["Ocupación", "Noches disponibles", reporte["ocupacion"]["noches_disponibles"]])
    escritor.writerow(["Ocupación", "Porcentaje", reporte["ocupacion"]["porcentaje"]])
    for key, title, columns in (
        ("habitaciones", "Hospedaje estimado por habitación", ("numero_habitacion", "tipo", "ingreso_estimado")),
        ("servicios", "Servicios solicitados", ("nombre_servicio", "categoria", "ingreso")),
        ("metodos_pago", "Pagos por método y estado", ("metodo_pago", "tipo_tarjeta", "marca_tarjeta", "estado", "cantidad", "monto")),
        ("origenes", "Comparativa Web y Presencial", ("origen", "reservas", "abonos", "cobrado")),
        ("estados_reserva", "Reservas por estado", ("estado", "cantidad")),
    ):
        escritor.writerow([])
        escritor.writerow([title])
        escritor.writerow(list(columns))
        for fila in reporte[key]:
            escritor.writerow([fila.get(columna, "") for columna in columns])
    buffer.seek(0)
    contenido = "\ufeff" + buffer.getvalue()
    return StreamingResponse(
        iter([contenido]), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=reporte_operativo.csv"},
    )


@router.post("/respaldo", dependencies=[Depends(administrador_actual)])
def generar_respaldo_manual():
    """Crea una copia inmediata de la base de datos en /respaldos."""
    destino = respaldar_base_datos()
    return {
        "mensaje": "Respaldo generado correctamente." if destino else "No hay base de datos para respaldar.",
        "archivo": destino.name if destino else None,
    }


@router.get("/resumen/csv", dependencies=[Depends(administrador_actual)])
def exportar_resumen_csv():
    """Exporta el resumen general y la ocupación mensual en formato CSV."""
    resumen = repo.resumen()
    ocupacion = repo.ocupacion_mensual()

    buffer = io.StringIO()
    escritor = csv.writer(buffer)
    escritor.writerow(["Reporte general del hotel"])
    escritor.writerow(["Total de habitaciones", resumen["total_habitaciones"]])
    escritor.writerow(["Total de huéspedes", resumen["total_huespedes"]])
    escritor.writerow(["Ingresos confirmados estimados (L)",
                       resumen["ingresos_confirmados_estimados"]])
    escritor.writerow([])
    escritor.writerow(["Reservas por estado"])
    for estado, total in resumen["reservas_por_estado"].items():
        escritor.writerow([estado, total])
    escritor.writerow([])
    escritor.writerow(["Ocupación mensual"])
    escritor.writerow(["Mes", "Noches reservadas", "Noches disponibles", "Ocupación %"])
    for fila in ocupacion:
        escritor.writerow([
            fila["etiqueta"], fila["noches_reservadas"],
            fila["noches_disponibles"], fila["ocupacion_porcentaje"],
        ])

    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=reporte_hotel.csv"
        },
    )
