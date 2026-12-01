from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from agentes.agente.nucleo import Agente
from agentes.mcp.herramientas_mcp import HerramientasMCP, MCPInvocationError
from agentes.mcp.politica_mcp import PoliticaMCP, aprobar_borrador_en_consola


ROOT = Path(__file__).resolve().parents[1]


def test_politica_mcp_bloquea_escritura_si_no_hay_aprobacion():
    veredicto = PoliticaMCP().evaluar(
        "crear_reserva_borrador",
        {"isbn": "978-0132350884"},
        1,
    )

    assert veredicto.permitido is False
    assert "no se configuró aprobación humana" in veredicto.motivo


def test_politica_mcp_registra_aprobacion_humana():
    politica = PoliticaMCP(aprobar_escritura=lambda _args, _paso: True)

    veredicto = politica.evaluar(
        "crear_reserva_borrador",
        {"isbn": "978-0132350884"},
        1,
    )

    assert veredicto.permitido is True
    assert veredicto.aprobacion_humana is True


def test_politica_mcp_bloquea_si_persona_rechaza_escritura():
    politica = PoliticaMCP(aprobar_escritura=lambda _args, _paso: False)

    veredicto = politica.evaluar(
        "crear_reserva_borrador",
        {"isbn": "978-0132350884"},
        1,
    )

    assert veredicto.permitido is False
    assert veredicto.aprobacion_humana is False


def test_aprobacion_por_consola_reintenta_respuesta_invalida(monkeypatch, capsys):
    respuestas = iter(["quizá", "s"])
    monkeypatch.setattr("builtins.input", lambda _: next(respuestas))

    aprobada = aprobar_borrador_en_consola(
        {"isbn": "978-0132350884", "estudiante_ref": "demo_e4_01"},
        4,
    )

    salida = capsys.readouterr().out
    assert aprobada is True
    assert "no descuenta inventario" in salida
    assert "Respuesta no válida" in salida


def test_herramienta_mcp_registra_solicitud_y_respuesta_estructurada(tmp_path):
    archivo_espia = tmp_path / "trafico.jsonl"
    herramientas = HerramientasMCP(ROOT, archivo_espia)

    resultado = herramientas.buscar_libro("Clean Code")

    assert resultado["result"][0]["titulo"] == "Clean Code"
    evento = json.loads(archivo_espia.read_text(encoding="utf-8").splitlines()[0])
    assert evento["request"]["method"] == "tools/call"
    assert evento["request"]["params"]["name"] == "buscar_libro"
    assert evento["response"]["is_error"] is False
    assert evento["response"]["result"]["structuredContent"] == resultado
    assert evento["request_bytes"] > 0
    assert evento["response_bytes"] > 0
    assert evento["latency_ms"] >= 0


def test_herramienta_mcp_expone_error_y_registra_la_correccion(tmp_path):
    archivo_espia = tmp_path / "trafico.jsonl"
    herramientas = HerramientasMCP(ROOT, archivo_espia)

    with pytest.raises(MCPInvocationError, match="at least 2 characters"):
        herramientas.buscar_libro("C")
    resultado = herramientas.buscar_libro("Clean Code")

    eventos = [
        json.loads(linea)
        for linea in archivo_espia.read_text(encoding="utf-8").splitlines()
    ]
    assert resultado["result"][0]["titulo"] == "Clean Code"
    assert len(eventos) == 2
    assert eventos[0]["response"]["is_error"] is True
    assert eventos[1]["response"]["is_error"] is False


@pytest.mark.parametrize(
    ("aprobada", "cantidad_llamadas", "estado_aprobacion"),
    [(True, 1, "APROBADA"), (False, 0, "RECHAZADA")],
)
def test_agente_solo_ejecuta_escritura_con_aprobacion_y_la_registra(
    tmp_path,
    aprobada,
    cantidad_llamadas,
    estado_aprobacion,
):
    class ModeloFijo:
        def __init__(self) -> None:
            self.decisiones = iter(
                [
                    {
                        "pensamiento": "Solicito el borrador después de consultar.",
                        "accion": "crear_reserva_borrador",
                        "args": {
                            "isbn": "978-0132350884",
                            "estudiante_ref": "demo_e4_01",
                            "idempotency_key": str(uuid4()),
                        },
                    },
                    {"pensamiento": "Terminé.", "final": "Fin de la prueba."},
                ]
            )
            self.ultima_respuesta = ""

        def decidir(self, _historial: list[dict[str, Any]]) -> dict[str, Any]:
            decision = next(self.decisiones)
            self.ultima_respuesta = json.dumps(decision, ensure_ascii=False)
            return decision

    class HerramientasFalsas:
        def __init__(self) -> None:
            self.llamadas_escritura = 0

        def catalogo(self) -> dict[str, str]:
            return {"crear_reserva_borrador": "Crea un borrador de reserva."}

        def crear_reserva_borrador(self, **_args: Any) -> str:
            self.llamadas_escritura += 1
            return "PENDIENTE_REVISION"

    herramientas = HerramientasFalsas()
    traza = tmp_path / "traza.jsonl"
    trayectoria = tmp_path / "trayectoria.json"
    agente = Agente(
        modelo=ModeloFijo(),
        herramientas=herramientas,
        politica=PoliticaMCP(
            aprobar_escritura=lambda _args, _paso: aprobada
        ),
        objetivo="Prueba de aprobación humana de escritura MCP.",
        traza_archivo=traza,
        trayectoria_archivo=trayectoria,
    )

    agente.ejecutar()

    eventos = [json.loads(linea) for linea in traza.read_text(encoding="utf-8").splitlines()]
    aprobaciones = [
        evento for evento in eventos if evento["tipo"] == "aprobacion_humana"
    ]
    assert herramientas.llamadas_escritura == cantidad_llamadas
    assert len(aprobaciones) == 1
    assert aprobaciones[0]["estado"] == estado_aprobacion
