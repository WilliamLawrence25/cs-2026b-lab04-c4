from __future__ import annotations

import argparse
import ast
import asyncio
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


ROOT = Path(__file__).resolve().parents[1]
CATALOG_MARKER = "Herramientas MCP disponibles: "


def cargar_traza(path: Path) -> list[dict[str, Any]]:
    try:
        lineas = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise ValueError(f"No se pudo leer la traza {path}: {error}") from error
    registros: list[dict[str, Any]] = []
    for numero, linea in enumerate(lineas, start=1):
        if not linea.strip():
            continue
        try:
            registro = json.loads(linea)
        except json.JSONDecodeError as error:
            raise ValueError(f"JSON inválido en {path}, línea {numero}.") from error
        if not isinstance(registro, dict):
            raise ValueError(f"Registro inválido en {path}, línea {numero}.")
        peticion = registro.get("request")
        if not isinstance(peticion, dict) or not isinstance(peticion.get("method"), str):
            raise ValueError(f"Falta request.method en {path}, línea {numero}.")
        for campo in ("request_bytes", "response_bytes", "latency_ms"):
            valor = registro.get(campo)
            if isinstance(valor, bool) or not isinstance(valor, int | float):
                raise ValueError(f"{campo} inválido en {path}, línea {numero}.")
            if not math.isfinite(valor) or valor < 0:
                raise ValueError(f"{campo} inválido en {path}, línea {numero}.")
        registros.append(registro)
    if not registros:
        raise ValueError(f"La traza no contiene intercambios MCP: {path}.")
    return registros


def resumir(registros: list[dict[str, Any]]) -> dict[str, Any]:
    if not registros:
        raise ValueError("No se pueden resumir intercambios MCP si la traza está vacía.")
    metodos: dict[str, list[dict[str, Any]]] = defaultdict(list)
    herramientas: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for registro in registros:
        peticion = registro["request"]
        metodos[peticion["method"]].append(registro)
        nombre = peticion.get("params", {}).get("name")
        if isinstance(nombre, str):
            herramientas[nombre].append(registro)

    def grupo(items: list[dict[str, Any]]) -> dict[str, Any]:
        latencias = [float(item["latency_ms"]) for item in items]
        return {
            "intercambios": len(items),
            "latencia_media_ms": round(sum(latencias) / len(latencias), 3),
            "latencia_min_ms": round(min(latencias), 3),
            "latencia_max_ms": round(max(latencias), 3),
            "bytes_solicitud": sum(item["request_bytes"] for item in items),
            "bytes_respuesta": sum(item["response_bytes"] for item in items),
            "errores": sum(
                bool(item.get("response", {}).get("is_error")) for item in items
            ),
        }

    total = grupo(registros)
    total["mensajes"] = total["intercambios"] * 2
    total["bytes"] = total["bytes_solicitud"] + total["bytes_respuesta"]
    return {
        "total": total,
        "por_metodo": {metodo: grupo(items) for metodo, items in sorted(metodos.items())},
        "por_herramienta": {
            nombre: grupo(items) for nombre, items in sorted(herramientas.items())
        },
    }


def generar_mermaid(registros: list[dict[str, Any]]) -> str:
    lineas = [
        "sequenceDiagram",
        "    autonumber",
        "    participant A as Agente E4",
        "    participant S as Servidor MCP",
    ]
    for registro in registros:
        peticion = registro["request"]
        metodo = peticion["method"]
        parametros = peticion.get("params", {})
        nombre = parametros.get("name")
        etiqueta = f"{metodo}: {nombre}" if nombre else metodo
        estado = "ERROR" if registro.get("response", {}).get("is_error") else "OK"
        bytes_total = registro["request_bytes"] + registro["response_bytes"]
        latencia = float(registro["latency_ms"])
        lineas.append(f"    A->>S: {etiqueta}")
        lineas.append(
            f"    S-->>A: {estado}, {bytes_total} B, {latencia:.3f} ms"
        )
    lineas.append(
        "    Note over A,S: Intercambios logicos capturados; no incluye initialize ni tools/list"
    )
    return "\n".join(lineas) + "\n"


def catalogo_base_desde_traza(path: Path) -> str:
    for numero, linea in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not linea.strip():
            continue
        try:
            evento = json.loads(linea)
        except json.JSONDecodeError as error:
            raise ValueError(f"JSON inválido en trayectoria, línea {numero}.") from error
        texto = evento.get("texto")
        if evento.get("tipo") == "objetivo" and isinstance(texto, str):
            if CATALOG_MARKER not in texto:
                raise ValueError("El evento objetivo no incluye el catálogo MCP de E4.")
            catalogo = texto.split(CATALOG_MARKER, 1)[1]
            try:
                ast.literal_eval(catalogo)
            except (ValueError, SyntaxError) as error:
                raise ValueError("No se pudo interpretar el catálogo MCP original de E4.") from error
            return catalogo
    raise ValueError(f"No se encontró el objetivo del agente en {path}.")


async def catalogo_actual() -> dict[str, str]:
    parametros = StdioServerParameters(
        command=sys.executable,
        args=["-m", "agentes.mcp.servidor"],
        cwd=ROOT,
    )
    async with stdio_client(parametros) as (lectura, escritura):
        async with ClientSession(lectura, escritura) as sesion:
            await sesion.initialize()
            resultado = await sesion.list_tools()
    return {
        herramienta.name: (
            f"{herramienta.description or ''} "
            f"args: {json.dumps(herramienta.input_schema.get('properties', {}), ensure_ascii=False)}"
        ).strip()
        for herramienta in resultado.tools
    }


def estimar_tokens(texto: str) -> int:
    return math.ceil(len(texto.encode("utf-8")) / 4)


def medir_catalogo(original: str, actual: dict[str, str]) -> dict[str, Any]:
    texto_actual = str(actual)
    tokens_original = estimar_tokens(original)
    tokens_actual = estimar_tokens(texto_actual)
    reduccion = tokens_original - tokens_actual
    porcentaje = (reduccion / tokens_original * 100) if tokens_original else 0
    return {
        "herramientas_originales": len(ast.literal_eval(original)),
        "herramientas_actuales": len(actual),
        "bytes_originales": len(original.encode("utf-8")),
        "bytes_actuales": len(texto_actual.encode("utf-8")),
        "tokens_aproximados_originales": tokens_original,
        "tokens_aproximados_actuales": tokens_actual,
        "reduccion_tokens_aproximados": reduccion,
        "reduccion_porcentual": round(porcentaje, 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Genera el diagrama Mermaid y métricas desde el tráfico MCP de E4."
    )
    parser.add_argument(
        "--trace",
        type=Path,
        default=Path("agentes/trazas/e4-mcp-biblio-trafico.jsonl"),
    )
    parser.add_argument(
        "--agent-trace",
        type=Path,
        default=Path("agentes/trazas/e4-mcp-biblio.jsonl"),
    )
    parser.add_argument(
        "--diagram",
        type=Path,
        default=Path("agentes/trazas/e4-mcp-biblio.mmd"),
    )
    args = parser.parse_args()
    rutas = [args.trace, args.agent_trace, args.diagram]
    rutas_absolutas = [(ROOT / ruta).resolve() if not ruta.is_absolute() else ruta.resolve() for ruta in rutas]
    if any(ruta == ROOT or ROOT not in ruta.parents for ruta in rutas_absolutas):
        parser.error("Las rutas de entrada y salida deben permanecer dentro del proyecto.")
    if rutas_absolutas[0] == rutas_absolutas[1] or rutas_absolutas[2] in rutas_absolutas[:2]:
        parser.error("La traza, trayectoria y diagrama deben ser archivos distintos.")

    trace_path, agent_trace_path, diagram_path = rutas_absolutas
    try:
        registros = cargar_traza(trace_path)
        resumen = resumir(registros)
        catalogo_original = catalogo_base_desde_traza(agent_trace_path)
        catalogo_nuevo = asyncio.run(catalogo_actual())
        tokens = medir_catalogo(catalogo_original, catalogo_nuevo)
        diagrama = generar_mermaid(registros)
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))

    diagram_path.parent.mkdir(parents=True, exist_ok=True)
    diagram_path.write_text(diagrama, encoding="utf-8")
    print(json.dumps({"trafico": resumen, "catalogo": tokens}, ensure_ascii=False, indent=2))
    print(f"\nDiagrama generado: {diagram_path.relative_to(ROOT)}")
    print("Estimación de tokens: bytes UTF-8 / 4; no equivale a un tokenizer de modelo.")


if __name__ == "__main__":
    main()
