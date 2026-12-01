from __future__ import annotations

import asyncio
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


class MCPInvocationError(RuntimeError):
    """Error de herramienta devuelto por el servidor MCP."""


class HerramientasMCP:
    def __init__(self, raiz: str | Path, archivo_espia: str | Path):
        self.raiz = Path(raiz).resolve()
        self.archivo_espia = Path(archivo_espia)
        if not self.archivo_espia.is_absolute():
            self.archivo_espia = self.raiz / self.archivo_espia
        self._catalogo: dict[str, str] | None = None

    def _parametros_servidor(self) -> StdioServerParameters:
        return StdioServerParameters(
            command=sys.executable,
            args=["-m", "agentes.mcp.servidor"],
            cwd=self.raiz,
        )

    async def _cargar_catalogo(self) -> dict[str, str]:
        async with stdio_client(self._parametros_servidor()) as (lectura, escritura):
            async with ClientSession(lectura, escritura) as sesion:
                await sesion.initialize()
                herramientas = await sesion.list_tools()
        return {
            herramienta.name: (
                f"{herramienta.description or ''} "
                f"args: {json.dumps(herramienta.input_schema.get('properties', {}), ensure_ascii=False)}"
            ).strip()
            for herramienta in herramientas.tools
        }

    def catalogo(self) -> dict[str, str]:
        if self._catalogo is None:
            self._catalogo = asyncio.run(self._cargar_catalogo())
        return self._catalogo.copy()

    def _registrar_trafico(
        self,
        request_id: str,
        herramienta: str,
        argumentos: dict[str, Any],
        respuesta: dict[str, Any],
        inicio: float,
    ) -> None:
        peticion = {
            "method": "tools/call",
            "params": {"name": herramienta, "arguments": argumentos},
        }
        evento = {
            "tipo": "intercambio_logico_mcp",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "id_local": request_id,
            "request": peticion,
            "response": respuesta,
            "request_bytes": len(
                json.dumps(peticion, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            ),
            "response_bytes": len(
                json.dumps(respuesta, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            ),
            "latency_ms": round((time.perf_counter() - inicio) * 1000, 3),
        }
        self.archivo_espia.parent.mkdir(parents=True, exist_ok=True)
        with self.archivo_espia.open("a", encoding="utf-8") as archivo:
            archivo.write(json.dumps(evento, ensure_ascii=False) + "\n")

    async def _llamar(
        self, herramienta: str, argumentos: dict[str, Any]
    ) -> Any:
        request_id = str(uuid4())
        async with stdio_client(self._parametros_servidor()) as (lectura, escritura):
            async with ClientSession(lectura, escritura) as sesion:
                await sesion.initialize()
                inicio = time.perf_counter()
                resultado = await sesion.call_tool(herramienta, argumentos)

        texto = [
            bloque.text
            for bloque in resultado.content
            if getattr(bloque, "type", None) == "text"
        ]
        respuesta = {
            "is_error": resultado.is_error,
            "result": {
                "structuredContent": resultado.structured_content,
                "content": texto,
            },
        }
        self._registrar_trafico(
            request_id,
            herramienta,
            argumentos,
            respuesta,
            inicio,
        )
        if resultado.is_error:
            mensaje = "\n".join(texto) or f"La herramienta MCP {herramienta} falló."
            raise MCPInvocationError(mensaje)
        if resultado.structured_content is not None:
            return resultado.structured_content
        if texto:
            return "\n".join(texto)
        raise MCPInvocationError(
            f"La herramienta MCP {herramienta} no devolvió contenido."
        )

    def _invocar(self, herramienta: str, argumentos: dict[str, Any]) -> Any:
        return asyncio.run(self._llamar(herramienta, argumentos))

    def buscar_libro(self, consulta: str, limite: int = 10) -> Any:
        return self._invocar(
            "buscar_libro",
            {"consulta": consulta, "limite": limite},
        )

    def prestamos_vencidos(self, fecha_corte: str, limite: int = 50) -> Any:
        return self._invocar(
            "prestamos_vencidos",
            {"fecha_corte": fecha_corte, "limite": limite},
        )

    def calcular_multa_atraso(
        self,
        fecha_limite: str,
        fecha_devolucion: str,
        tarifa_diaria: float = 2.0,
    ) -> Any:
        return self._invocar(
            "calcular_multa_atraso",
            {
                "fecha_limite": fecha_limite,
                "fecha_devolucion": fecha_devolucion,
                "tarifa_diaria": tarifa_diaria,
            },
        )

    def crear_reserva_borrador(
        self,
        isbn: str,
        estudiante_ref: str,
        idempotency_key: str,
    ) -> Any:
        return self._invocar(
            "crear_reserva_borrador",
            {
                "isbn": isbn,
                "estudiante_ref": estudiante_ref,
                "idempotency_key": idempotency_key,
            },
        )
