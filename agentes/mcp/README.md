# Servidor MCP BiblioUNSA

Servidor de demostración del laboratorio 11. Usa el SDK oficial MCP 2.x y el
transporte `stdio`; no conecta a servicios externos ni usa datos reales.

## Instalación y exploración

Desde la raíz del repositorio:

```bash
.venv/bin/python -m pip install -r agentes/mcp/requirements.txt
.venv/bin/python cliente/explorar.py
```

El cliente explora herramientas, recursos, plantilla de recurso y prompt; además
ejecuta llamadas válidas de ejemplo y una llamada con entrada inválida. Para
conectar otro host, ejecutar `.venv/bin/python -m agentes.mcp.servidor` como
proceso MCP con transporte `stdio`, usando la raíz del repositorio como directorio
de trabajo.

El servidor usa datos ficticios en memoria. Los borradores solo existen durante
el proceso y se pierden al finalizar; crear uno no confirma la reserva ni modifica
el inventario. Las consultas de vencimientos y multas reutilizan las reglas del
dominio en `src/prestamos/dominio.py`.

## E3: pruebas e Inspector

Ejecuta las pruebas de contrato y regresión con:

```bash
.venv/bin/python -m pytest tests/test_servidor_mcp.py
```

La guía para MCP Inspector y las tres capturas requeridas está en
[`pruebas/inspector.md`](../../pruebas/inspector.md).
