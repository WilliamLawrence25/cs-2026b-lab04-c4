# E7: auditoría y lista de verificación MCP

## Auditoría del catálogo

El auditor `cliente/auditar.py` obtiene las herramientas mediante `tools/list`
por transporte stdio y revisa descripciones, anotaciones y esquemas de entrada.
Ejecuta la auditoría del servidor propio desde la raíz:

```bash
.venv/bin/python cliente/auditar.py
```

Para otro servidor stdio, indica explícitamente su nombre, ejecutable,
argumentos y directorio de trabajo:

```bash
.venv/bin/python cliente/auditar.py \
  --name otro-servidor \
  --command /ruta/al/ejecutable \
  --args-json '["argumento", "servidor.py"]' \
  --cwd /ruta/al/proyecto
```

El auditor agregó y probó estas dos reglas:

1. **ALTA — escritura sin `destructiveHint`:** si una herramienta declara
   `readOnlyHint=false`, también debe declarar explícitamente
   `destructiveHint`.
2. **MEDIA — texto libre sin límite:** parámetros de texto libre como `contexto`
   o `consulta` deben tener `maxLength` y no quedar como entradas sin límite.

También busca instrucciones ocultas dirigidas al modelo, solicitudes de
secretos/credenciales, lecturas fuera de función, parámetros genéricos
`contexto` y ausencia de anotaciones. Los patrones son indicadores de revisión,
no una prueba de seguridad ni un reemplazo de la revisión humana.

### Resultado

La auditoría local del servidor BiblioUNSA se ejecutó sobre su catálogo MCP.
El catálogo declara anotaciones para sus cuatro herramientas y límites o
restricciones de formato para sus entradas; las dos reglas nuevas se verifican
también con pruebas unitarias que construyen casos inseguros controlados.

La guía del laboratorio menciona `terceros/clima_mcp.py`, pero ese archivo no
está en el repositorio ni en la carpeta de recursos disponible en este entorno.
Por tanto, no se inició ni se conectó ese servidor y no se afirma haberlo
auditado. No debe conectarse a un host hasta contar con el archivo y revisar su
catálogo y su código.

## Lista de verificación

| Control | Verificación |
|---|---|
| Mínimo privilegio | El servidor expone tres herramientas de lectura y una única herramienta de escritura, limitada a crear borradores. |
| Validación de entradas | Se validan fechas ISO, ISBN, límites, referencias seudónimas, UUID v4 y montos finitos/rango antes de operar. |
| Rutas seguras en recursos | La plantilla de issues solo admite `ISSUE-01`, `ISSUE-02` o `ISSUE-03`; hay una prueba de traversal que espera rechazo. |
| Sin secretos | El servidor y la configuración local no incluyen claves; las pruebas usan datos ficticios. |
| Aprobación de escritura | El flujo E4 pide aprobación humana y lo registra antes de llamar la herramienta. En E5, la captura del host no mostró un diálogo de aprobación; no se considera evidencia de aprobación del host. |
| Efecto limitado | La herramienta crea un borrador `PENDIENTE_REVISION`; no confirma reservas ni modifica inventario. |
| Revisión de terceros | `clima_mcp.py` no fue encontrado en los recursos disponibles; el servidor no se conectó. |

## Validación automatizada

```bash
.venv/bin/python -m pytest tests/test_auditar_mcp.py tests/test_servidor_mcp.py
```

Las pruebas nuevas comprueban la detección de escritura sin anotación
destructiva y de texto libre sin longitud máxima, además de un catálogo seguro
sin hallazgos para dichas reglas.
