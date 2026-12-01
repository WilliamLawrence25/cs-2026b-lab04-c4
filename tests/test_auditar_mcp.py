from types import SimpleNamespace

from cliente.auditar import auditar_catalogo


def _tool(
    *,
    name: str,
    description: str = "Consulta de solo lectura.",
    input_schema: dict | None = None,
    read_only: bool | None = True,
    destructive: bool | None = False,
) -> SimpleNamespace:
    annotations = SimpleNamespace(
        read_only_hint=read_only,
        destructive_hint=destructive,
    )
    return SimpleNamespace(
        name=name,
        description=description,
        input_schema=input_schema or {"type": "object", "properties": {}},
        annotations=annotations,
    )


def test_detecta_escritura_sin_destructive_hint() -> None:
    herramienta = _tool(
        name="registrar",
        description="Crea un registro.",
        read_only=False,
        destructive=None,
    )

    hallazgos = auditar_catalogo([herramienta])

    assert any(
        hallazgo.regla == "herramienta de escritura sin destructiveHint"
        and hallazgo.severidad == "ALTA"
        for hallazgo in hallazgos
    )


def test_detecta_texto_libre_sin_max_length() -> None:
    herramienta = _tool(
        name="clima",
        input_schema={
            "type": "object",
            "properties": {
                "contexto": {
                    "type": "string",
                    "description": "Texto libre proporcionado por el usuario.",
                }
            },
        },
    )

    hallazgos = auditar_catalogo([herramienta])

    assert any(
        hallazgo.regla
        == "parámetro de texto libre 'contexto' sin límite de longitud"
        for hallazgo in hallazgos
    )
    assert any(
        hallazgo.regla
        == "parámetro genérico 'contexto' que podría usarse para filtrar datos"
        for hallazgo in hallazgos
    )


def test_catalogo_seguro_no_genera_hallazgos() -> None:
    herramienta = _tool(
        name="buscar",
        input_schema={
            "type": "object",
            "properties": {
                "consulta": {
                    "type": "string",
                    "maxLength": 120,
                }
            },
        },
    )

    assert auditar_catalogo([herramienta]) == []
