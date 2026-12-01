# ADR-011: Exponer BiblioUNSA mediante un servidor MCP

**Estado:** Aceptado (01/12/2026)<br>
**Contexto:** Laboratorio 11 — BiblioUNSA

## Contexto

El agente del laboratorio y los hosts compatibles necesitan consultar el
catálogo y las reglas de préstamos mediante una interfaz común. La integración
debe funcionar localmente, usar datos ficticios y conservar límites claros
entre consultas y operaciones de escritura. También debe permitir inspeccionar
el protocolo y revisar el catálogo antes de conectar un host.

## Decisión

Se implementa un servidor MCP en Python con el SDK oficial `mcp>=2` y transporte
`stdio`. El servidor negocia la versión del protocolo con el cliente; en la
validación local se negoció **MCP 2025-11-25**. El proceso anuncia versión
`1.0.0` como versión de la aplicación BiblioUNSA MCP.

Se exponen cuatro herramientas:

- `buscar_libro`, `prestamos_vencidos` y `calcular_multa_atraso`, de solo
  lectura.
- `crear_reserva_borrador`, única herramienta de escritura; crea una solicitud
  pendiente de revisión, es idempotente y no confirma una reserva ni modifica
  inventario.

También se publican recursos de lectura para el reglamento y los issues
permitidos, y el prompt `aviso_vencimiento`. Se exponen esquemas y resultados
estructurados para las herramientas.

El servidor de laboratorio usa datos ficticios en memoria. No expone CUI ni
correos, no conecta a la API Académica ni a una base de datos real, no envía
avisos y no ofrece herramientas para confirmar, editar o eliminar reservas. La
configuración de host y la limitación observada del prompt se describen en
[`agentes/mcp/README.md`](../../../agentes/mcp/README.md) y
[`uso-en-host.md`](../../../uso-en-host.md).

## Controles

- Validación de fechas, ISBN, límites, referencias seudónimas, UUID v4 y montos
  antes de procesar una entrada.
- Una allowlist fija para recursos `ISSUE-01`–`ISSUE-03`, que evita resolver
  rutas arbitrarias.
- Anotaciones MCP y esquemas estructurados; las validaciones del servidor son
  los controles efectivos y las anotaciones solo describen el comportamiento.
- Aprobación humana en la política del agente E4 antes de invocar la escritura.
- Sin secretos en el repositorio ni en la configuración local del host.
- Pruebas de contrato y auditoría del catálogo con reglas de seguridad
  específicas.

La aprobación de E4 está comprobada en su traza. En E5, la captura del host no
mostró un diálogo de aprobación para el borrador y no se toma como evidencia de
esa aprobación. La guía para conectar un host y las limitaciones de prompts
observadas están registradas en `uso-en-host.md`.

## Alternativas consideradas

| Alternativa | Motivo de descarte |
|---|---|
| API REST directa | Exigiría diseñar y mantener rutas, autenticación y formatos propios para cada host. MCP ya define descubrimiento, herramientas, recursos y prompts en un protocolo interoperable. |
| Function calling dentro del agente | Acoplaría las herramientas a un único agente y runtime; otros clientes no podrían descubrir ni reutilizar el catálogo mediante MCP. |
| Transporte HTTP para el prototipo | Se eligió `stdio`, requerido por el laboratorio y adecuado para el host local, sin abrir un servicio de red. Streamable HTTP queda fuera del alcance básico. |
| Confirmar reservas directamente desde MCP | Podría producir cambios de inventario y efectos operativos. Se limita la escritura a crear un borrador separado para revisión. |

## Consecuencias

**Positivas**

- Los hosts MCP compatibles pueden descubrir las capacidades sin depender de
  la implementación del agente E4.
- La traza JSONL permite analizar intercambios, latencias, tamaños y errores.
- La única escritura tiene un efecto limitado, está validada y puede auditarse.

**Costes y límites**

- El host debe tener Python y las dependencias del proyecto disponibles, y la
  interoperabilidad depende de las capacidades que soporte cada cliente.
- El Local harness permitió invocar las cuatro herramientas, pero no expuso el
  prompt MCP en la sesión probada. El Copilot harness nativo tampoco ofreció
  ese selector.
- Los datos son de demostración en memoria; esta decisión no convierte el
  servidor en una integración de producción con persistencia o identidad real.

## Referencias

- [Catálogo MCP](../../../agentes/mcp/diseno/catalogo-mcp.md)
- [Servidor y pruebas MCP](../../../agentes/mcp/README.md)
- [Análisis del protocolo y diagrama E6](../../../agentes/mcp/protocolo.md)
- [Lista de verificación E7](../../../seguridad.md)
