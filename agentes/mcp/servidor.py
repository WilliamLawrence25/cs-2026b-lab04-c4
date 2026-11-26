from __future__ import annotations

import re
from datetime import date, datetime, time, timezone
from math import isfinite
from pathlib import Path
from typing import Annotated, Literal, TypedDict
from uuid import UUID, uuid4

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError
from mcp.server.mcpserver.server import ToolAnnotations
from pydantic import Field

from src.prestamos.dominio import (
    EstadoPrestamo,
    Estudiante,
    Libro,
    Multa,
    Prestamo,
)


class LibroEncontrado(TypedDict):
    isbn: str
    titulo: str
    copias_disponibles: int


class PrestamoVencido(TypedDict):
    prestamo_id: str
    isbn: str
    titulo: str
    fecha_limite: str
    dias_atraso: int


class CalculoMulta(TypedDict):
    dias_cobrables: int
    tarifa_diaria: float
    monto_soles: float


class ReservaBorrador(TypedDict):
    borrador_id: str
    isbn: str
    estado: Literal["PENDIENTE_REVISION"]
    creado_en: str


_ROOT = Path(__file__).resolve().parents[2]
_LIBROS = [
    Libro(isbn="978-0132350884", titulo="Clean Code", copias_disponibles=2),
    Libro(isbn="978-0201633610", titulo="Design Patterns", copias_disponibles=1),
]
_PRESTAMOS = [
    Prestamo(
        estudiante=Estudiante(cui="00000001", correo="demo1@example.invalid"),
        libro=_LIBROS[0],
        id=UUID("00000000-0000-4000-8000-000000000001"),
        fecha_inicio=datetime(2026, 11, 1, 10),
        fecha_limite=datetime(2026, 11, 20, 18),
        estado=EstadoPrestamo.PRESTADO,
    ),
    Prestamo(
        estudiante=Estudiante(cui="00000002", correo="demo2@example.invalid"),
        libro=_LIBROS[1],
        id=UUID("00000000-0000-4000-8000-000000000002"),
        fecha_inicio=datetime(2026, 11, 1, 10),
        fecha_limite=datetime(2026, 11, 15, 18),
        fecha_devolucion=datetime(2026, 11, 14, 14),
        estado=EstadoPrestamo.DEVUELTO,
    ),
]
_ISSUE_FILES = {
    "ISSUE-01": _ROOT / "issues" / "ISSUE-01.md",
    "ISSUE-02": _ROOT / "issues" / "ISSUE-02.md",
    "ISSUE-03": _ROOT / "issues" / "ISSUE-03.md",
}
_RESERVAS_POR_CLAVE: dict[str, tuple[str, str, ReservaBorrador]] = {}

server = MCPServer(
    name="BiblioUNSA MCP",
    title="Servidor MCP de BiblioUNSA",
    description="Consultas de demostración y creación de borradores de reserva.",
    version="1.0.0",
)


def _fecha_iso(valor: str, parametro: str) -> date:
    try:
        fecha = date.fromisoformat(valor)
    except (TypeError, ValueError) as error:
        raise ToolError(
            f"{parametro} debe ser una fecha válida con formato YYYY-MM-DD."
        ) from error
    if fecha.isoformat() != valor:
        raise ToolError(f"{parametro} debe usar exactamente el formato YYYY-MM-DD.")
    return fecha


def _isbn_normalizado(valor: str) -> str:
    if not isinstance(valor, str):
        raise ToolError("isbn debe ser una cadena ISBN-10 o ISBN-13 válida.")
    isbn = valor.replace("-", "").replace(" ", "").upper()
    if re.fullmatch(r"\d{9}[\dX]", isbn):
        suma = sum((10 - indice) * int(digito) for indice, digito in enumerate(isbn[:9]))
        ultimo = 10 if isbn[-1] == "X" else int(isbn[-1])
        if (suma + ultimo) % 11 == 0:
            return isbn
    if re.fullmatch(r"\d{13}", isbn):
        suma = sum(
            int(digito) * (1 if indice % 2 == 0 else 3)
            for indice, digito in enumerate(isbn[:12])
        )
        if (suma + int(isbn[-1])) % 10 == 0:
            return isbn
    raise ToolError("isbn no es válido; envía un ISBN-10 o ISBN-13 con dígito verificador correcto.")


def _limite_valido(limite: int, minimo: int, maximo: int) -> None:
    if isinstance(limite, bool) or not isinstance(limite, int) or not minimo <= limite <= maximo:
        raise ToolError(f"limite debe ser un entero entre {minimo} y {maximo}.")


@server.tool(
    description=(
        "Busca libros por coincidencia parcial, sin distinguir mayúsculas, en título o ISBN. "
        "Solo usa datos ficticios y no modifica ejemplares."
    ),
    annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False),
    structured_output=True,
)
def buscar_libro(
    consulta: Annotated[
        str,
        Field(
            description="Texto parcial del título o ISBN, entre 2 y 120 caracteres.",
            min_length=2,
            max_length=120,
        ),
    ],
    limite: Annotated[
        int,
        Field(description="Máximo de resultados: entero entre 1 y 25.", ge=1, le=25),
    ] = 10,
) -> list[LibroEncontrado]:
    consulta = consulta.strip() if isinstance(consulta, str) else ""
    if not 2 <= len(consulta) <= 120:
        raise ToolError("consulta debe tener entre 2 y 120 caracteres no vacíos.")
    _limite_valido(limite, 1, 25)
    termino = consulta.casefold()
    coincidencias = [
        libro
        for libro in _LIBROS
        if termino in libro.titulo.casefold() or termino in libro.isbn.casefold()
    ][:limite]
    return [
        {
            "isbn": libro.isbn,
            "titulo": libro.titulo,
            "copias_disponibles": libro.copias_disponibles,
        }
        for libro in coincidencias
    ]


@server.tool(
    description=(
        "Lista préstamos vencidos a la fecha indicada. La fecha de corte incluye todo ese día; "
        "los préstamos devueltos se excluyen y no se exponen datos personales."
    ),
    annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False),
    structured_output=True,
)
def prestamos_vencidos(
    fecha_corte: Annotated[
        str,
        Field(
            description="Fecha de corte con formato YYYY-MM-DD; incluye todo ese día.",
            pattern=r"^\d{4}-\d{2}-\d{2}$",
        ),
    ],
    limite: Annotated[
        int,
        Field(description="Máximo de resultados: entero entre 1 y 100.", ge=1, le=100),
    ] = 50,
) -> list[PrestamoVencido]:
    corte = _fecha_iso(fecha_corte, "fecha_corte")
    _limite_valido(limite, 1, 100)
    instante_corte = datetime.combine(corte, time.max)
    vencidos = [
        prestamo
        for prestamo in _PRESTAMOS
        if prestamo.esta_vencido(instante_corte)
    ][:limite]
    return [
        {
            "prestamo_id": str(prestamo.id),
            "isbn": prestamo.libro.isbn,
            "titulo": prestamo.libro.titulo,
            "fecha_limite": prestamo.fecha_limite.date().isoformat(),
            "dias_atraso": max((corte - prestamo.fecha_limite.date()).days, 0),
        }
        for prestamo in vencidos
    ]


@server.tool(
    description=(
        "Calcula días cobrables y multa usando Multa.calcular_monto_atraso; "
        "excluye domingos y no persiste el cálculo."
    ),
    annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False),
    structured_output=True,
)
def calcular_multa_atraso(
    fecha_limite: Annotated[
        str,
        Field(
            description="Fecha de vencimiento con formato YYYY-MM-DD.",
            pattern=r"^\d{4}-\d{2}-\d{2}$",
        ),
    ],
    fecha_devolucion: Annotated[
        str,
        Field(
            description="Fecha de devolución con formato YYYY-MM-DD.",
            pattern=r"^\d{4}-\d{2}-\d{2}$",
        ),
    ],
    tarifa_diaria: Annotated[
        float,
        Field(description="Tarifa en soles entre 0 y 1000.", ge=0, le=1000),
    ] = 2.0,
) -> CalculoMulta:
    limite = _fecha_iso(fecha_limite, "fecha_limite")
    devolucion = _fecha_iso(fecha_devolucion, "fecha_devolucion")
    if isinstance(tarifa_diaria, bool) or not isinstance(tarifa_diaria, int | float):
        raise ToolError("tarifa_diaria debe ser un número entre 0 y 1000.")
    tarifa = float(tarifa_diaria)
    if not isfinite(tarifa) or not 0 <= tarifa <= 1000:
        raise ToolError("tarifa_diaria debe ser un número entre 0 y 1000.")
    fecha_limite_dt = datetime.combine(limite, time.min)
    fecha_devolucion_dt = datetime.combine(devolucion, time.min)
    dias_cobrables = Multa.calcular_dias_cobrables(
        fecha_limite_dt,
        fecha_devolucion_dt,
    )
    monto = Multa().calcular_monto_atraso(
        fecha_limite_dt,
        fecha_devolucion_dt,
        tarifa,
    )
    return {
        "dias_cobrables": dias_cobrables,
        "tarifa_diaria": tarifa,
        "monto_soles": monto,
    }


@server.tool(
    description=(
        "Crea un borrador de reserva pendiente de revisión humana. No confirma la reserva, "
        "no modifica inventario y admite reintentos idempotentes."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
    ),
    structured_output=True,
)
def crear_reserva_borrador(
    isbn: Annotated[
        str,
        Field(description="ISBN-10 o ISBN-13 válido, existente en el catálogo."),
    ],
    estudiante_ref: Annotated[
        str,
        Field(
            description=(
                "Referencia seudónima de 6–64 caracteres ASCII; no envíes CUI ni correo."
            ),
            min_length=6,
            max_length=64,
            pattern=r"^[A-Za-z0-9_-]+$",
        ),
    ],
    idempotency_key: Annotated[
        str,
        Field(description="UUID versión 4 para que los reintentos no dupliquen borradores."),
    ],
) -> ReservaBorrador:
    isbn_normalizado = _isbn_normalizado(isbn)
    libro = next(
        (
            elemento
            for elemento in _LIBROS
            if _isbn_normalizado(elemento.isbn) == isbn_normalizado
        ),
        None,
    )
    if libro is None:
        raise ToolError("isbn no existe en el catálogo de demostración; busca un libro primero.")
    if not isinstance(estudiante_ref, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{6,64}", estudiante_ref
    ):
        raise ToolError(
            "estudiante_ref debe tener 6–64 caracteres ASCII: letras, números, guion o guion bajo; "
            "no envíes CUI ni correo."
        )
    try:
        clave = UUID(idempotency_key)
    except (TypeError, ValueError, AttributeError) as error:
        raise ToolError("idempotency_key debe ser un UUID versión 4.") from error
    if clave.version != 4:
        raise ToolError("idempotency_key debe ser un UUID versión 4.")
    clave_canonica = str(clave)
    solicitud_previa = _RESERVAS_POR_CLAVE.get(clave_canonica)
    if solicitud_previa is not None:
        isbn_previo, referencia_previa, resultado_previo = solicitud_previa
        if (isbn_previo, referencia_previa) != (isbn_normalizado, estudiante_ref):
            raise ToolError(
                "idempotency_key ya se usó con otros datos; genera un UUID v4 nuevo."
            )
        return resultado_previo.copy()
    resultado: ReservaBorrador = {
        "borrador_id": str(uuid4()),
        "isbn": libro.isbn,
        "estado": "PENDIENTE_REVISION",
        "creado_en": datetime.now(timezone.utc).isoformat(),
    }
    _RESERVAS_POR_CLAVE[clave_canonica] = (
        isbn_normalizado,
        estudiante_ref,
        resultado,
    )
    return resultado.copy()


@server.resource(
    "biblio://reglamento/prestamos",
    name="Reglamento de préstamos",
    description="Resumen de reglas de préstamo y vencimiento para la demostración.",
    mime_type="text/markdown",
)
def reglamento_prestamos() -> str:
    return (
        "# Reglas de préstamos — BiblioUNSA\n\n"
        "- Las reservas se revisan antes de confirmarse.\n"
        "- Una reserva confirmada descuenta una copia disponible.\n"
        "- Los préstamos devueltos no se consideran vencidos.\n"
        "- La multa de demostración cuenta días de atraso y excluye domingos.\n"
        "- Los borradores creados por MCP requieren revisión del personal.\n"
        "- Los datos de este servidor son ficticios y no representan estudiantes reales.\n"
    )


@server.resource(
    "biblio://issues/{issue_id}",
    name="Criterios de issues",
    description="Lee uno de los tres issues permitidos del repositorio.",
    mime_type="text/markdown",
)
def issue_recurso(issue_id: str) -> str:
    ruta = _ISSUE_FILES.get(issue_id)
    if ruta is None:
        raise ResourceNotFoundError(
            "issue_id debe ser ISSUE-01, ISSUE-02 o ISSUE-03."
        )
    return ruta.read_text(encoding="utf-8")


@server.prompt(
    name="aviso_vencimiento",
    description="Redacta un aviso de vencimiento para revisión; no lo envía.",
)
def aviso_vencimiento(
    titulo: Annotated[
        str,
        Field(description="Título del libro, entre 1 y 200 caracteres.", min_length=1, max_length=200),
    ],
    fecha_limite: Annotated[
        str,
        Field(
            description="Fecha de vencimiento con formato YYYY-MM-DD.",
            pattern=r"^\d{4}-\d{2}-\d{2}$",
        ),
    ],
    dias_atraso: Annotated[
        int,
        Field(description="Cantidad de días de atraso, entero no negativo.", ge=0),
    ],
    monto_soles: Annotated[
        float,
        Field(description="Monto en soles no negativo.", ge=0),
    ],
) -> str:
    titulo = titulo.strip() if isinstance(titulo, str) else ""
    if not 1 <= len(titulo) <= 200:
        raise ToolError("titulo debe tener entre 1 y 200 caracteres no vacíos.")
    _fecha_iso(fecha_limite, "fecha_limite")
    if isinstance(dias_atraso, bool) or not isinstance(dias_atraso, int) or dias_atraso < 0:
        raise ToolError("dias_atraso debe ser un entero mayor o igual a cero.")
    if isinstance(monto_soles, bool) or not isinstance(monto_soles, int | float):
        raise ToolError("monto_soles debe ser un número mayor o igual a cero.")
    monto = float(monto_soles)
    if not isfinite(monto) or monto < 0:
        raise ToolError("monto_soles debe ser un número mayor o igual a cero.")
    return (
        "Redacta en español un aviso breve y respetuoso para que el personal lo revise. "
        "No inventes políticas, pagos ni consecuencias y no envíes el mensaje.\n\n"
        f"Título: {titulo}\n"
        f"Fecha límite: {fecha_limite}\n"
        f"Días de atraso: {dias_atraso}\n"
        f"Monto calculado: S/ {monto:.2f}"
    )


def main() -> None:
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
