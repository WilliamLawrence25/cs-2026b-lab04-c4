# E6: análisis del protocolo MCP y costo de contexto

## Diagrama de secuencia

El diagrama se genera a partir de los intercambios lógicos registrados durante
E4:

```bash
.venv/bin/python cliente/traza_mcp.py
```

El comando lee `agentes/trazas/e4-mcp-biblio-trafico.jsonl`, contrasta el
catálogo anterior con el catálogo MCP actual y genera
[`../trazas/e4-mcp-biblio.mmd`](../trazas/e4-mcp-biblio.mmd). El archivo `.mmd`
se puede renderizar con Mermaid.

## Métricas de E4

La traza contiene cuatro llamadas `tools/call`: búsqueda inválida, búsqueda
corregida, consulta de vencimientos y creación aprobada del borrador. Cada
intercambio contabiliza la solicitud y su respuesta capturadas por el espía;
no representa todos los mensajes del transporte. En particular, el espía no
registra `initialize`, `tools/list`, el inicio del proceso ni bytes crudos de
stdio.

| Método / herramienta | Intercambios | Latencia media | Rango | Bytes solicitud | Bytes respuesta | Errores |
|---|---:|---:|---:|---:|---:|---:|
| `tools/call` (total) | 4 | 196.433 ms | 180.175–231.849 ms | 509 | 1416 | 1 |
| `buscar_libro` | 2 | 206.831 ms | 181.813–231.849 ms | 203 | 590 | 1 |
| `prestamos_vencidos` | 1 | 191.897 ms | 191.897 ms | 115 | 413 | 0 |
| `crear_reserva_borrador` | 1 | 180.175 ms | 180.175 ms | 191 | 413 | 0 |
| **Total** | **4** | **196.433 ms** | **180.175–231.849 ms** | **509** | **1416** | **1** |

En total son **8 mensajes lógicos** (4 solicitudes y 4 respuestas), con **1925
bytes** en los intercambios medidos. El único error fue la búsqueda con una
consulta demasiado corta; el agente leyó el error y corrigió la consulta.
Los tiempos corresponden a esta ejecución local y no son una garantía de
rendimiento.

## Optimización del catálogo

Se acortaron las descripciones de las herramientas y de sus parámetros para
quitar repeticiones y conservar los elementos que ayudan al agente a decidir:
operación, campos devueltos, reglas de fecha, datos ficticios, ausencia de
persistencia y el carácter pendiente/idempotente de la escritura. No se
fusionaron herramientas. Sus nombres, parámetros, límites, anotaciones,
salidas y validaciones no cambiaron.

| Medición del texto de catálogo entregado al agente | Antes (E4) | Después |
|---|---:|---:|
| Herramientas | 4 | 4 |
| Bytes UTF-8 | 2330 | 2014 |
| Tokens aproximados | 583 | 504 |
| Reducción | — | **79 tokens (13.6 %)** |

La estimación usa `techo(bytes UTF-8 / 4)`, no el tokenizador de un modelo; sirve
para comparar ambos catálogos con el mismo criterio y no es una cifra exacta de
tokens facturados. El catálogo anterior se recupera del objetivo guardado en la
traza del agente E4; el posterior se consulta al servidor MCP en ejecución.

## Selección de herramientas

La trayectoria E4 muestra que el agente eligió `buscar_libro`, corrigió la
entrada inválida, eligió `prestamos_vencidos` para la consulta de vencimientos
y solo después de dos consultas y aprobación humana eligió
`crear_reserva_borrador`. Las capturas E5 muestran resultados coherentes con
consultas de búsqueda y vencimientos, y registran explícitamente
`calcular_multa_atraso` para el cálculo de multa.

No se ejecutó otra sesión de modelo después de acortar las descripciones. Por
ello, las evidencias demuestran selección correcta antes de la optimización y
compatibilidad del catálogo optimizado, pero no permiten afirmar que se haya
medido nuevamente la decisión del modelo. Los nombres, esquemas y contratos se
mantuvieron; las pruebas MCP verifican esos contratos.

## Validación

```bash
.venv/bin/python -m pytest tests/test_traza_mcp.py tests/test_servidor_mcp.py
```

Resultado: **17 pruebas aprobadas**.
