# E3: MCP Inspector

## Ejecución

Desde la raíz del repositorio, con el entorno Python del proyecto:

```bash
npx --yes @modelcontextprotocol/inspector .venv/bin/python -m agentes.mcp.servidor
```

En la interfaz de MCP Inspector, conecta con el transporte `stdio` y verifica
que el comando y los argumentos correspondan al servidor de BiblioUNSA.
Guarda las capturas en `pruebas/evidencias/` usando los nombres indicados abajo.
Las imágenes deben mostrar la interfaz real del Inspector; no se sustituyen por
salidas de terminal.

## Capturas requeridas

1. **Catálogo de herramientas — `pruebas/evidencias/e3-catalogo.png`.** Muestra
   las cuatro herramientas, sus descripciones y que solo
   `crear_reserva_borrador` está marcada como escritura.
2. **Llamada correcta — `pruebas/evidencias/e3-llamada-correcta.png`.** Ejecuta
   `buscar_libro` con `consulta=Clean Code` y muestra el resultado estructurado.
3. **Llamada con error — `pruebas/evidencias/e3-llamada-error.png`.** Ejecuta
   `buscar_libro` con `consulta` vacía o con espacios y muestra el error que
   indica el rango válido de 2 a 120 caracteres.

## Estado

Las pruebas automatizadas de contrato se ejecutan sin LLM ni red con:

```bash
.venv/bin/python -m pytest tests/test_servidor_mcp.py
```

Pendiente: insertar las tres capturas tomadas en MCP Inspector después de abrir
la interfaz en el equipo.
