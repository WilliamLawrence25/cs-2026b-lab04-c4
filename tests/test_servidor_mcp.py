from __future__ import annotations

from uuid import uuid4

import pytest
from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError

from agentes.mcp.servidor import server


pytestmark = pytest.mark.anyio


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


async def test_catalogo_tiene_nombres_descripciones_y_esquemas_estables():
    primera_lectura = await server.list_tools()
    segunda_lectura = await server.list_tools()

    assert [herramienta.name for herramienta in primera_lectura] == [
        "buscar_libro",
        "prestamos_vencidos",
        "calcular_multa_atraso",
        "crear_reserva_borrador",
    ]
    assert [
        (herramienta.name, herramienta.description, herramienta.input_schema)
        for herramienta in primera_lectura
    ] == [
        (herramienta.name, herramienta.description, herramienta.input_schema)
        for herramienta in segunda_lectura
    ]
    assert all(herramienta.description for herramienta in primera_lectura)


async def test_catalogo_anota_exactamente_una_herramienta_de_escritura():
    herramientas = await server.list_tools()
    escrituras = [
        herramienta
        for herramienta in herramientas
        if herramienta.annotations and herramienta.annotations.read_only_hint is False
    ]

    assert [herramienta.name for herramienta in escrituras] == ["crear_reserva_borrador"]
    assert escrituras[0].annotations.destructive_hint is False
    assert escrituras[0].annotations.idempotent_hint is True


async def test_todas_las_herramientas_publican_esquema_de_salida():
    herramientas = await server.list_tools()

    assert all(herramienta.output_schema for herramienta in herramientas)
    assert herramientas[0].output_schema["type"] == "object"


async def test_busqueda_devuelve_contenido_estructurado():
    resultado = await server.call_tool("buscar_libro", {"consulta": "Clean Code"})

    assert resultado.is_error is False
    assert resultado.structured_content == {
        "result": [
            {
                "isbn": "978-0132350884",
                "titulo": "Clean Code",
                "copias_disponibles": 2,
            }
        ]
    }


async def test_consulta_invalida_devuelve_error_que_indica_como_corregirla():
    with pytest.raises(ToolError) as error:
        await server.call_tool("buscar_libro", {"consulta": "  "})

    assert "consulta" in str(error.value)
    assert "2 y 120" in str(error.value)


async def test_prestamos_vencidos_excluye_devuelto_y_no_expone_datos_personales():
    resultado = await server.call_tool(
        "prestamos_vencidos",
        {"fecha_corte": "2026-11-26"},
    )

    assert resultado.is_error is False
    prestamos = resultado.structured_content["result"]
    assert [prestamo["prestamo_id"] for prestamo in prestamos] == [
        "00000000-0000-4000-8000-000000000001"
    ]
    assert all("cui" not in prestamo and "correo" not in prestamo for prestamo in prestamos)


async def test_calculo_de_multa_reutiliza_regla_del_dominio():
    resultado = await server.call_tool(
        "calcular_multa_atraso",
        {
            "fecha_limite": "2026-11-20",
            "fecha_devolucion": "2026-11-26",
        },
    )

    assert resultado.is_error is False
    assert resultado.structured_content == {
        "dias_cobrables": 5,
        "tarifa_diaria": 2.0,
        "monto_soles": 10.0,
    }


async def test_fecha_invalida_devuelve_error_util():
    with pytest.raises(ToolError) as error:
        await server.call_tool(
            "prestamos_vencidos",
            {"fecha_corte": "2026-02-30"},
        )

    assert "fecha_corte" in str(error.value)
    assert "YYYY-MM-DD" in str(error.value)


async def test_borrador_pendiente_no_modifica_inventario():
    inventario_antes = await server.call_tool(
        "buscar_libro",
        {"consulta": "Clean Code"},
    )
    borrador = await server.call_tool(
        "crear_reserva_borrador",
        {
            "isbn": "978-0132350884",
            "estudiante_ref": "prueba_001",
            "idempotency_key": str(uuid4()),
        },
    )
    inventario_despues = await server.call_tool(
        "buscar_libro",
        {"consulta": "Clean Code"},
    )

    assert borrador.is_error is False
    assert borrador.structured_content["estado"] == "PENDIENTE_REVISION"
    assert (
        inventario_antes.structured_content
        == inventario_despues.structured_content
    )


async def test_creacion_de_borrador_es_idempotente():
    argumentos = {
        "isbn": "978-0132350884",
        "estudiante_ref": "prueba_002",
        "idempotency_key": str(uuid4()),
    }

    primera_respuesta = await server.call_tool("crear_reserva_borrador", argumentos)
    reintento = await server.call_tool("crear_reserva_borrador", argumentos)

    assert primera_respuesta.is_error is False
    assert reintento.is_error is False
    assert primera_respuesta.structured_content == reintento.structured_content


async def test_clave_idempotente_reutilizada_con_otros_datos_es_rechazada():
    clave = str(uuid4())
    await server.call_tool(
        "crear_reserva_borrador",
        {
            "isbn": "978-0132350884",
            "estudiante_ref": "prueba_003",
            "idempotency_key": clave,
        },
    )

    with pytest.raises(ToolError) as error:
        await server.call_tool(
            "crear_reserva_borrador",
            {
                "isbn": "978-0201633610",
                "estudiante_ref": "prueba_003",
                "idempotency_key": clave,
            },
        )

    assert "idempotency_key" in str(error.value)
    assert "UUID v4 nuevo" in str(error.value)


async def test_plantilla_de_recurso_lee_issue_de_lista_permitida():
    recursos = await server.read_resource("biblio://issues/ISSUE-03")

    assert "Un préstamo ya devuelto sigue figurando como vencido" in recursos[0].content


async def test_plantilla_de_recurso_rechaza_rutas_con_traversal():
    with pytest.raises(ResourceNotFoundError):
        await server.read_resource("biblio://issues/../../README.md")


async def test_prompt_de_aviso_devuelve_plantilla_sin_enviar_mensaje():
    prompt = await server.get_prompt(
        "aviso_vencimiento",
        {
            "titulo": "Clean Code",
            "fecha_limite": "2026-11-20",
            "dias_atraso": 6,
            "monto_soles": 12.0,
        },
    )

    texto = prompt.messages[0].content.text
    assert "Clean Code" in texto
    assert "S/ 12.00" in texto
    assert "no envíes el mensaje" in texto
