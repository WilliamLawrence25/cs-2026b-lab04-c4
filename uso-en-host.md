# E5: Uso de BiblioUNSA desde un host MCP real

## Host y conexión

Host elegido: **VS Code, Local harness (conexión MCP administrada por el editor)**.

La configuración del workspace está en [`.vscode/mcp.json`](./.vscode/mcp.json).
Registra el servidor local `bibliounsa` sobre `stdio` y ejecuta el intérprete
`.venv/bin/python` desde la raíz del proyecto. No usa claves ni se conecta a
servicios externos.

**Importante:** el Copilot harness nativo no ofrece el selector de prompts MCP.
En la prueba de este workspace, el Local harness también informó que
`/mcp.bibliounsa.aviso_vencimiento` no está disponible en la sesión, aunque sí
conectó las cuatro herramientas. Por eso esa consulta queda registrada como no
completada; no se atribuye al prompt una respuesta generada manualmente.

Para activarlo:

1. Abre en VS Code la raíz del repositorio y confirma que existe `.venv`.
2. Abre `.vscode/mcp.json`. Pulsa **Start** sobre `bibliounsa` si VS Code lo
   solicita, o abre la paleta con `Ctrl+Shift+P`, ejecuta **MCP: List Servers**,
   selecciona `bibliounsa` y elige **Start**.
3. Abre Copilot Chat en una sesión **Local** y comprueba en el selector de
   herramientas que aparecen las herramientas de `bibliounsa`.
4. Antes de aceptar la llamada de escritura, inspecciona el nombre y los
   argumentos. `crear_reserva_borrador` solo agrega un borrador de demostración
   en memoria; acepta únicamente la llamada descrita en la consulta 5.

Si `.venv/bin/python` no existe, instala primero las dependencias con
`.venv/bin/python -m pip install -r agentes/mcp/requirements.txt`. En Windows,
ajusta `command` a `${workspaceFolder}\\.venv\\Scripts\\python.exe`; conserva
`cwd` como `${workspaceFolder}`.

## Registro de consultas

El servidor usa datos ficticios. Las consultas de la tabla son el guion para
ejecutar en Copilot Agent; completa **herramientas elegidas**, **permiso** y
**resultado** después de cada ejecución real. No marques una llamada como
realizada basándote únicamente en la prueba local con MCP Inspector o el cliente
del laboratorio.

| # | Consulta en lenguaje natural | Herramienta o prompt MCP elegido por el host | ¿Pidió permiso? | Resultado correcto / observación |
|---|---|---|---|---|
| 1 | Busca el libro Clean Code e indica cuántas copias aparecen disponibles. | `buscar_libro` | No se mostró solicitud de permiso. | Correcto: el catálogo informó 2 copias disponibles. Verificado en VS Code Local. |
| 2 | ¿Qué préstamos están vencidos al 1 de diciembre de 2026? No incluyas datos personales. | `prestamos_vencidos` | No se mostró solicitud de permiso. | Correcto: informó 1 préstamo vencido de Clean Code, con 11 días de atraso. |
| 3 | Calcula la multa para una devolución el 26 de noviembre de 2026 si vencía el 20 de noviembre de 2026. | `calcular_multa_atraso` | No se mostró solicitud de permiso. | Correcto: calculó 5 días cobrables, excluyendo el domingo, por un total de S/ 10. |
| 4 | Ejecuta el prompt de servidor `/mcp.bibliounsa.aviso_vencimiento` con título `Clean Code`, fecha límite `2026-11-20`, `6` días de atraso y monto `12.00`. Usa su resultado para redactar un aviso breve para revisión; no lo envíes. | No disponible en esta sesión; el host indicó que no reconoce ese prompt. | No aplica. | No completado. La respuesta del host indicó que solo veía las cuatro herramientas. |
| 5 | Busca Clean Code y prepara un borrador de reserva para la referencia ficticia `demo_e5_01`. Antes de crear el borrador, explícame qué datos enviarás y espera mi autorización. | El chat informó que preparó un borrador; la captura no muestra el nombre de la herramienta ejecutada. | No se mostró solicitud de permiso antes del resultado. | El chat reportó Clean Code, ISBN `978-0132350884`, referencia `demo_e5_01`, estado pendiente de revisión e inventario sin cambios. ID informado: `cc3d7a60-243b-4c2c-90e7-e595ab32c555`. |

La consulta 4 requiere otro host que sí permita invocar prompts MCP, o una
alternativa autorizada por el docente. En la consulta 5, la captura confirma la
respuesta del chat, pero no muestra el registro de la herramienta; por eso el
nombre de la llamada queda sin verificar. El borrador de demostración es
temporal y no modifica el inventario.

## Evidencia sugerida

Las capturas compartidas muestran las consultas de lectura y multa, y el intento
del prompt seguido del resultado de borrador. No se ve una solicitud de
aprobación para la escritura. Registra los nombres de las capturas al guardarlas:

- Captura de consulta de lectura: pendiente.
- Captura de escritura y aprobación: pendiente.
