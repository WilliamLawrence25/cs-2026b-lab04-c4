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

## E4: agente del Lab 10 usando MCP

Desde la raíz del proyecto:

```bash
.venv/bin/python -m agentes.mcp.ejecutar_e4
```

El ejecutor reutiliza `ModeloInteractivo` y el núcleo ReAct del Lab 10. Copia
cada contexto al asistente y pega una sola decisión JSON por turno. El escenario
busca Clean Code, consulta préstamos vencidos, corrige una consulta demasiado
corta a partir del error MCP y propone crear un borrador. La política detiene la
ejecución para pedir aprobación humana; si no está configurada o se rechaza, la
escritura se bloquea.

La integración registra la trayectoria del agente y una traza JSONL de las
llamadas y respuestas MCP. Las rutas por defecto son:

- `agentes/trayectorias/e4-mcp-biblio.json`
- `agentes/trazas/e4-mcp-biblio.jsonl`
- `agentes/trazas/e4-mcp-biblio-trafico.jsonl`

El adaptador inicia el servidor local por `stdio` en cada llamada. El espía
registra intercambios lógicos `tools/call` y su tamaño/latencia, no captura bytes
crudos del transporte.

## E5: conexión desde VS Code

La configuración del editor está en [`.vscode/mcp.json`](../../.vscode/mcp.json)
y el guion/registro de las consultas está en
[`uso-en-host.md`](../../uso-en-host.md). La prueba de este workspace conectó
las herramientas en el Local harness, pero no expuso el prompt
`aviso_vencimiento`. El Copilot harness nativo tampoco ofrece el selector de
prompts MCP.

## E6: análisis del protocolo

Desde la raíz del proyecto, ejecuta `.venv/bin/python cliente/traza_mcp.py` para
generar el diagrama Mermaid desde el tráfico E4 y medir latencias, bytes y el
tamaño comparado del catálogo. El análisis y sus limitaciones están en
[`protocolo.md`](./protocolo.md); el diagrama queda en
[`agentes/trazas/e4-mcp-biblio.mmd`](../trazas/e4-mcp-biblio.mmd).

## E7: auditoría y controles

Ejecuta `.venv/bin/python cliente/auditar.py` para revisar el catálogo MCP local.
Las reglas, la lista de verificación y el alcance de la auditoría están en
[`seguridad.md`](../../seguridad.md).
