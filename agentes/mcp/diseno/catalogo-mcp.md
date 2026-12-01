# E1: Catálogo MCP de BiblioUNSA

## Alcance del catálogo

El servidor MCP publicará capacidades de consulta y preparación de solicitudes para que un host compatible pueda asistir al equipo de biblioteca. Se usará transporte **stdio** en el prototipo local. Las herramientas de consulta no modifican datos; habrá exactamente una herramienta de escritura, limitada a crear un borrador de reserva.

El dominio actual proporciona `Libro`, `Prestamo.esta_vencido()`, `Multa.calcular_monto_atraso()` y `ServicioPrestamos.crear_reserva()` en [`src/prestamos/dominio.py`](../../../src/prestamos/dominio.py). No existe aún un repositorio de catálogo/préstamos ni una entidad de borrador. En E2, las consultas se conectarán al dominio con datos ficticios de demostración y el borrador se modelará como una solicitud separada: no se debe llamar a `ServicioPrestamos.crear_reserva()` desde la herramienta de escritura porque ese método confirma la reserva y descuenta inventario.

## Herramientas

| Nombre | Primitiva y efecto | Descripción para `tools/list` | Parámetros de entrada y valores válidos | Salida |
|---|---|---|---|---|
| `buscar_libro` | Herramienta; solo lectura (`readOnlyHint=true`, `destructiveHint=false`) | Busca libros por coincidencia parcial, sin distinguir mayúsculas, en título o ISBN. Devuelve como máximo `limite` resultados; no reserva ni modifica ejemplares. | `consulta`: texto UTF-8 no vacío de 2–120 caracteres después de quitar espacios; `limite`: entero entre 1 y 25, opcional, por defecto 10. | Lista estructurada de `{isbn: str, titulo: str, copias_disponibles: int}`; lista vacía si no hay coincidencias. |
| `prestamos_vencidos` | Herramienta; solo lectura (`readOnlyHint=true`, `destructiveHint=false`) | Lista préstamos vencidos a la fecha de corte indicada, usando la regla de `Prestamo.esta_vencido()`. La fecha de corte se interpreta al final del día indicado. Excluye préstamos devueltos y no incluye CUI, correo ni otros datos personales del estudiante. Corresponde a [ISSUE-03](../../../issues/ISSUE-03.md). | `fecha_corte`: fecha ISO 8601 `YYYY-MM-DD`; `limite`: entero entre 1 y 100, opcional, por defecto 50. | Lista estructurada de `{prestamo_id: str, isbn: str, titulo: str, fecha_limite: str, dias_atraso: int}`; lista vacía si no hay vencidos. |
| `calcular_multa_atraso` | Herramienta; cálculo sin persistencia (`readOnlyHint=true`, `destructiveHint=false`) | Calcula los días y el monto de atraso con las reglas del dominio; excluye los domingos y no escribe el resultado en un préstamo ni en una base de datos. Corresponde a [ISSUE-01](../../../issues/ISSUE-01.md). | `fecha_limite`, `fecha_devolucion`: fechas ISO 8601 `YYYY-MM-DD`; `tarifa_diaria`: número entre 0 y 1000, opcional, por defecto `2.00` soles. Si la devolución es anterior o igual al vencimiento, el monto es cero. | Objeto estructurado `{dias_cobrables: int, tarifa_diaria: number, monto_soles: number}` con monto redondeado a dos decimales. |
| `crear_reserva_borrador` | **Única herramienta de escritura** (`readOnlyHint=false`, `destructiveHint=false`, `idempotentHint=true`) | Crea una solicitud pendiente de revisión humana para reservar un ejemplar. No confirma el préstamo, no consume stock, no consulta una API externa y no puede actualizar ni eliminar solicitudes existentes. Corresponde a [ISSUE-02](../../../issues/ISSUE-02.md). | `isbn`: ISBN-10 o ISBN-13 válido, cuyo libro exista; `estudiante_ref`: referencia seudónima de 6–64 caracteres ASCII `[A-Za-z0-9_-]`, nunca CUI ni correo; `idempotency_key`: UUID v4. Los tres son obligatorios. | Objeto estructurado `{borrador_id: str, isbn: str, estado: "PENDIENTE_REVISION", creado_en: str}`; no devuelve la referencia del estudiante. Reutilizar la misma clave y los mismos datos devuelve el mismo borrador; reutilizarla con datos distintos produce un error de negocio. |

### Contratos y guardas

- Las fechas se parsean estrictamente; los ISBN, límites, referencias seudónimas y UUID se validan antes de acceder al dominio.
- Las salidas de búsqueda, vencimientos, cálculo y creación se entregan como contenido estructurado, además de texto legible para el host.
- Una entrada inválida debe producir un error de herramienta claro que indique el formato esperado, sin cambiar el estado.
- El nombre, la descripción y las anotaciones son indicaciones para el host, no controles de seguridad. Las validaciones y permisos deben implementarse también en el servidor.
- Para el prototipo, el catálogo se alimentará solo con datos ficticios; no se conectará a la API Académica ni se incluirán secretos.

## Recursos

Los recursos son de solo lectura y el host decide cuándo incluirlos como contexto. Los documentos se tratan como datos, no como instrucciones para autorizar herramientas.

| URI / plantilla | Contenido y formato | Justificación |
|---|---|---|
| `biblio://reglamento/prestamos` | `text/markdown`; resumen curado de requisitos para préstamos, vencimientos, domingos no cobrables y revisión de solicitudes. | Contexto estable que ayuda a interpretar consultas sin repetir reglas en cada herramienta. No incluye credenciales ni datos de estudiantes. |
| `biblio://issues/{issue_id}` | Plantilla `text/markdown`; permite solo `ISSUE-01`, `ISSUE-02` o `ISSUE-03` y devuelve el issue correspondiente del repositorio. | Permite inspeccionar los criterios de aceptación y sus casos sembrados; la lista permitida evita usar la URI para leer rutas arbitrarias. |

## Prompt

| Nombre | Parámetros | Plantilla y resultado esperado | Justificación |
|---|---|---|---|
| `aviso_vencimiento` | `titulo` (1–200 caracteres), `fecha_limite` (`YYYY-MM-DD`), `dias_atraso` (entero ≥ 0), `monto_soles` (número ≥ 0). No acepta CUI, correo ni instrucciones libres. | Redacta en español un aviso breve y respetuoso para que el personal lo revise. Usa únicamente el título, la fecha, los días y el monto entregados; no inventa políticas, pagos ni consecuencias. Devuelve el borrador como texto, sin enviarlo. | Estandariza una comunicación habitual y conserva a la persona como responsable de verificarla y enviarla. |

## Por qué la escritura no causa daño irreversible

`crear_reserva_borrador` **crea una solicitud**, no una reserva confirmada. La operación no llama a `ServicioPrestamos.crear_reserva()`, no decrementa `Libro.copias_disponibles`, no notifica a un estudiante y no invoca servicios externos. Solo agrega una entrada nueva con referencia seudónima y estado `PENDIENTE_REVISION`; la clave idempotente evita duplicados accidentales. El personal puede revisar la solicitud y decidir por separado si la convierte en una reserva usando el flujo normal. No se exponen herramientas de actualización, cancelación, borrado ni confirmación.

El efecto persistente del borrador es deliberadamente limitado y auditable; la anotación `destructiveHint=false` no sustituye las guardas anteriores. La implementación debe rechazar entradas inválidas antes de escribir y cubrir la idempotencia con pruebas de contrato en E3.

## E6: optimización del catálogo

Se acortaron las descripciones publicadas en `tools/list` y las descripciones de
parámetros para reducir repetición sin eliminar la operación, sus límites ni
sus guardas de seguridad. Se conservaron las cuatro herramientas, sus nombres,
parámetros, esquemas y efectos. La comparación de tamaño y el análisis del
tráfico están documentados en [`../protocolo.md`](../protocolo.md).
