from __future__ import annotations

import argparse
from pathlib import Path

from agentes.agente.modelo import ModeloInteractivo
from agentes.agente.nucleo import Agente

from .herramientas_mcp import HerramientasMCP
from .politica_mcp import PoliticaMCP, aprobar_borrador_en_consola


def main() -> None:
    raiz = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Ejecuta el agente ReAct del Lab 10 con herramientas MCP de BiblioUNSA."
    )
    parser.add_argument("--trace", default="agentes/trazas/e4-mcp-biblio.jsonl")
    parser.add_argument(
        "--trajectory",
        default="agentes/trayectorias/e4-mcp-biblio.json",
    )
    parser.add_argument(
        "--spy",
        default="agentes/trazas/e4-mcp-biblio-trafico.jsonl",
    )
    args = parser.parse_args()

    archivos_salida = [
        (raiz / args.trace).resolve(),
        (raiz / args.trajectory).resolve(),
        (raiz / args.spy).resolve(),
    ]
    if any(archivo == raiz or raiz not in archivo.parents for archivo in archivos_salida):
        parser.error("Las rutas de evidencia deben permanecer dentro de la raíz del proyecto.")
    if len(set(archivos_salida)) != len(archivos_salida):
        parser.error("La traza, trayectoria y tráfico requieren rutas distintas.")
    existentes = [archivo for archivo in archivos_salida if archivo.exists()]
    if existentes:
        parser.error(
            "No se sobrescriben evidencias existentes; usa rutas nuevas con "
            "--trace, --trajectory y --spy: "
            + ", ".join(str(archivo.relative_to(raiz)) for archivo in existentes)
        )

    herramientas = HerramientasMCP(raiz, args.spy)
    objetivo = (
        "Resuelve esta consulta de biblioteca usando las herramientas MCP: "
        "busca el libro Clean Code, consulta los préstamos vencidos a la fecha "
        "2026-12-01 y prepara un borrador de reserva para la referencia seudónima "
        "demo_e4_01 solo después de comprobar el ISBN del libro. "
        "Empieza haciendo una llamada inválida a buscar_libro con una consulta "
        "demasiado corta, lee el error devuelto y corrige el argumento por tu cuenta. "
        "Usa al menos dos herramientas de consulta antes de solicitar la escritura. "
        "No inventes resultados y no intentes confirmar una reserva. "
        "La herramienta de escritura exige aprobación humana. "
        "Termina con un resumen claro de las consultas y el estado del borrador.\n\n"
        f"Herramientas MCP disponibles: {herramientas.catalogo()}"
    )

    agente = Agente(
        modelo=ModeloInteractivo(),
        herramientas=herramientas,
        politica=PoliticaMCP(aprobar_escritura=aprobar_borrador_en_consola),
        objetivo=objetivo,
        traza_archivo=raiz / args.trace,
        trayectoria_archivo=raiz / args.trajectory,
    )
    print(agente.ejecutar())
    print(f"Trayectoria: {args.trajectory}")
    print(f"Traza del agente: {args.trace}")
    print(f"Tráfico MCP: {args.spy}")


if __name__ == "__main__":
    main()
