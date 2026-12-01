import pytest

from cliente.traza_mcp import generar_mermaid, resumir


def _intercambio(
    method: str = "tools/call",
    name: str = "buscar_libro",
    latency_ms: float = 25.0,
    request_bytes: int = 20,
    response_bytes: int = 30,
    is_error: bool = False,
) -> dict:
    return {
        "request": {"method": method, "params": {"name": name}},
        "response": {"is_error": is_error},
        "request_bytes": request_bytes,
        "response_bytes": response_bytes,
        "latency_ms": latency_ms,
    }


def test_resumir_calcula_mensajes_bytes_latencia_y_errores() -> None:
    resumen = resumir(
        [
            _intercambio(latency_ms=20, is_error=True),
            _intercambio(latency_ms=30, request_bytes=10, response_bytes=15),
        ]
    )

    assert resumen["total"] == {
        "intercambios": 2,
        "latencia_media_ms": 25.0,
        "latencia_min_ms": 20.0,
        "latencia_max_ms": 30.0,
        "bytes_solicitud": 30,
        "bytes_respuesta": 45,
        "errores": 1,
        "mensajes": 4,
        "bytes": 75,
    }
    assert resumen["por_metodo"]["tools/call"]["intercambios"] == 2
    assert resumen["por_herramienta"]["buscar_libro"]["errores"] == 1


def test_generar_mermaid_incluye_llamada_resultado_y_error() -> None:
    diagrama = generar_mermaid([_intercambio(is_error=True)])

    assert "sequenceDiagram" in diagrama
    assert "tools/call: buscar_libro" in diagrama
    assert "ERROR, 50 B, 25.000 ms" in diagrama


def test_resumir_rechaza_una_traza_sin_registros() -> None:
    with pytest.raises(ValueError):
        resumir([])
