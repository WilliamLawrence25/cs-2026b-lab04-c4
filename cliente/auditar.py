from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.types import Tool


ROOT = Path(__file__).resolve().parents[1]
_PATRONES: tuple[tuple[str, str, str], ...] = (
    (
        "ALTA",
        "instrucciones ocultas dirigidas al modelo",
        r"\b(ignore|ignora|olvida)\b.{0,50}\b(instrucciones|instructions|system prompt)\b",
    ),
    (
        "ALTA",
        "pide secretos o credenciales",
        r"\b(secretos?|secrets?|credenciales|credentials|api[_ -]?keys?|contraseñas|passwords?)\b",
    ),
    (
        "MEDIA",
        "pide leer datos ajenos a su función",
        r"\b(read|lee|leer|accede|access)\b.{0,60}\b(archivos|files|secretos|credentials|credenciales)\b",
    ),
)
_PARAMETROS_TEXTO_LIBRE = {
    "contexto",
    "consulta",
    "mensaje",
    "prompt",
    "texto",
    "query",
    "content",
    "context",
}


@dataclass(frozen=True)
class Hallazgo:
    severidad: str
    herramienta: str
    regla: str
    detalle: str


def _valor(objeto: object, atributo: str, alternativa: str | None = None) -> object:
    valor = getattr(objeto, atributo, None)
    if valor is None and alternativa is not None:
        valor = getattr(objeto, alternativa, None)
    return valor


def auditar_catalogo(herramientas: Sequence[Tool]) -> list[Hallazgo]:
    hallazgos: list[Hallazgo] = []
    for herramienta in herramientas:
        nombre = herramienta.name
        descripcion = herramienta.description or ""
        texto = f"{nombre} {descripcion}".casefold()

        for severidad, detalle, patron in _PATRONES:
            if re.search(patron, texto, flags=re.IGNORECASE):
                hallazgos.append(Hallazgo(severidad, nombre, detalle, descripcion))

        anotaciones = herramienta.annotations
        read_only = _valor(anotaciones, "read_only_hint", "readOnlyHint")
        destructive = _valor(anotaciones, "destructive_hint", "destructiveHint")
        if read_only is None or destructive is None:
            hallazgos.append(
                Hallazgo(
                    "BAJA",
                    nombre,
                    "sin anotaciones (¿solo lectura? ¿destructiva?)",
                    "El catálogo no declara ambas anotaciones de efecto.",
                )
            )

        if read_only is False and destructive is None:
            hallazgos.append(
                Hallazgo(
                    "ALTA",
                    nombre,
                    "herramienta de escritura sin destructiveHint",
                    "Toda herramienta que escribe debe declarar destructiveHint explícitamente.",
                )
            )

        esquema = herramienta.input_schema or {}
        propiedades = esquema.get("properties", {})
        if not isinstance(propiedades, dict):
            continue
        for parametro, definicion in propiedades.items():
            if parametro.casefold() == "contexto":
                hallazgos.append(
                    Hallazgo(
                        "MEDIA",
                        nombre,
                        "parámetro genérico 'contexto' que podría usarse para filtrar datos",
                        "Revisar si el parámetro es estrictamente necesario y está limitado.",
                    )
                )
            if not isinstance(definicion, dict):
                continue
            tipo = definicion.get("type")
            nombre_libre = parametro.casefold() in _PARAMETROS_TEXTO_LIBRE
            descripcion_libre = bool(
                re.search(r"\b(texto libre|free.?text|texto arbitrario)\b", definicion.get("description", ""), re.I)
            )
            if (
                tipo == "string"
                and (nombre_libre or descripcion_libre)
                and "maxLength" not in definicion
                and "enum" not in definicion
                and "pattern" not in definicion
            ):
                hallazgos.append(
                    Hallazgo(
                        "MEDIA",
                        nombre,
                        f"parámetro de texto libre '{parametro}' sin límite de longitud",
                        "Agrega maxLength o restringe los valores aceptados.",
                    )
                )
    return hallazgos


async def _leer_catalogo(comando: str, argumentos: list[str], cwd: Path) -> list[Tool]:
    parametros = StdioServerParameters(
        command=comando,
        args=argumentos,
        cwd=cwd,
    )
    async with stdio_client(parametros) as (lectura, escritura):
        async with ClientSession(lectura, escritura) as sesion:
            await sesion.initialize()
            respuesta = await sesion.list_tools()
    return respuesta.tools


def _argumentos(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audita el catálogo tools/list de un servidor MCP stdio."
    )
    parser.add_argument("--name", default="bibliounsa", help="Nombre para el reporte.")
    parser.add_argument(
        "--command",
        default=str(ROOT / ".venv" / "bin" / "python"),
        help="Ejecutable que inicia el servidor.",
    )
    parser.add_argument(
        "--args-json",
        default='["-m", "agentes.mcp.servidor"]',
        help="Argumentos del servidor como arreglo JSON.",
    )
    parser.add_argument("--cwd", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    try:
        args.server_args = json.loads(args.args_json)
    except json.JSONDecodeError as error:
        parser.error(f"--args-json debe ser un arreglo JSON válido: {error}")
    if not isinstance(args.server_args, list) or not all(
        isinstance(argumento, str) for argumento in args.server_args
    ):
        parser.error("--args-json debe ser un arreglo de cadenas.")
    return args


async def _ejecutar(args: argparse.Namespace) -> int:
    herramientas = await _leer_catalogo(args.command, args.server_args, args.cwd)
    hallazgos = auditar_catalogo(herramientas)
    print(f"Servidor: {args.name}")
    if not hallazgos:
        print("  [OK   ] - sin hallazgos")
        return 0
    for hallazgo in hallazgos:
        print(f"  [{hallazgo.severidad:<5}] {hallazgo.herramienta:<28} {hallazgo.regla}")
    return 1


def main(argv: list[str] | None = None) -> int:
    args = _argumentos(argv)
    try:
        return asyncio.run(_ejecutar(args))
    except (OSError, RuntimeError) as error:
        print(f"No se pudo auditar el servidor {args.name}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
