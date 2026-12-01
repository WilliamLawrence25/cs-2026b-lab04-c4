import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


ROOT = Path(__file__).resolve().parents[1]


def imprimir(titulo: str, contenido: object) -> None:
    print(f"\n## {titulo}")
    if hasattr(contenido, "model_dump"):
        contenido = contenido.model_dump(mode="json")
    print(json.dumps(contenido, ensure_ascii=False, indent=2, default=str))


async def main() -> None:
    parametros = StdioServerParameters(
        command=sys.executable,
        args=["-m", "agentes.mcp.servidor"],
        cwd=ROOT,
    )
    async with stdio_client(parametros) as (lectura, escritura):
        async with ClientSession(lectura, escritura) as sesion:
            inicializacion = await sesion.initialize()
            imprimir("Servidor", inicializacion.server_info)
            catalogo = await sesion.list_tools()
            herramientas = catalogo.tools
            escrituras = [
                herramienta
                for herramienta in herramientas
                if herramienta.annotations
                and herramienta.annotations.read_only_hint is False
            ]
            if len(herramientas) != 4 or len(escrituras) != 1:
                raise RuntimeError("El catálogo debe tener cuatro herramientas y una sola escritura.")
            if escrituras[0].name != "crear_reserva_borrador":
                raise RuntimeError("La única herramienta de escritura no es crear_reserva_borrador.")
            imprimir("Herramientas", catalogo)
            imprimir("Recursos", await sesion.list_resources())
            imprimir("Plantillas de recursos", await sesion.list_resource_templates())
            imprimir("Prompts", await sesion.list_prompts())
            resultado = await sesion.call_tool(
                "buscar_libro",
                {"consulta": "Clean Code", "limite": 5},
            )
            contenido_busqueda = resultado.structured_content
            if contenido_busqueda is None or resultado.is_error:
                raise RuntimeError("La búsqueda no devolvió salida estructurada válida.")
            imprimir("Búsqueda de ejemplo", resultado)
            vencidos = await sesion.call_tool(
                "prestamos_vencidos",
                {"fecha_corte": "2026-11-26"},
            )
            imprimir("Préstamos vencidos de ejemplo", vencidos)
            multa = await sesion.call_tool(
                "calcular_multa_atraso",
                {
                    "fecha_limite": "2026-11-20",
                    "fecha_devolucion": "2026-11-26",
                    "tarifa_diaria": 2.0,
                },
            )
            imprimir("Cálculo de multa de ejemplo", multa)
            argumentos_borrador = {
                "isbn": "978-0132350884",
                "estudiante_ref": "demo_001",
                "idempotency_key": "123e4567-e89b-42d3-a456-426614174000",
            }
            borrador = await sesion.call_tool("crear_reserva_borrador", argumentos_borrador)
            reintento = await sesion.call_tool("crear_reserva_borrador", argumentos_borrador)
            if (
                borrador.is_error
                or reintento.is_error
                or borrador.structured_content is None
                or borrador.structured_content != reintento.structured_content
            ):
                raise RuntimeError("El borrador no es idempotente.")
            imprimir("Borrador pendiente de revisión", borrador)
            inventario_final = await sesion.call_tool(
                "buscar_libro",
                {"consulta": "Clean Code"},
            )
            contenido_inventario = inventario_final.structured_content
            if contenido_inventario is None or inventario_final.is_error:
                raise RuntimeError("No se pudo verificar el inventario después del borrador.")
            copias_iniciales = contenido_busqueda["result"][0]["copias_disponibles"]
            copias_finales = contenido_inventario["result"][0]["copias_disponibles"]
            if copias_iniciales != copias_finales:
                raise RuntimeError("Crear el borrador modificó el inventario.")
            imprimir(
                "Verificación del borrador",
                {
                    "idempotente": True,
                    "inventario_sin_cambios": True,
                },
            )
            error = await sesion.call_tool("buscar_libro", {"consulta": "  "})
            if not error.is_error:
                raise RuntimeError("La entrada inválida de demostración no produjo un error MCP.")
            imprimir(
                "Error útil de ejemplo",
                {
                    "is_error": error.is_error,
                    "mensaje": error.content[0].text if error.content else "",
                },
            )
            recurso = await sesion.read_resource(
                "biblio://issues/ISSUE-03"
            )
            imprimir("Recurso de ejemplo ISSUE-03", recurso)
            prompt = await sesion.get_prompt(
                "aviso_vencimiento",
                {
                    "titulo": "Clean Code",
                    "fecha_limite": "2026-11-20",
                    "dias_atraso": "6",
                    "monto_soles": "12.00",
                },
            )
            imprimir("Prompt de ejemplo", prompt)
            print("\nE2: comprobaciones MCP completadas correctamente.")


if __name__ == "__main__":
    asyncio.run(main())
