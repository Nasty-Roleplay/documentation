# Publicación de actualizaciones

Este procedimiento vincula el [historial público](../CHANGELOG.md) y el canal de actualizaciones de Discord. No despliega ni accede a producción, a la GM privada o a la base de datos.

## Cuándo publicar

Solo después de confirmar un despliegue en producción con cambios reales y de revisar las notas destinadas a los jugadores. Los commits, compilaciones, pruebas de laboratorio y merges no son despliegues.

La fecha es la del despliegue real. Usa un identificador único por despliegue y nunca lo reutilices. Si un despliegue falla, se revierte antes de validarse o no incluye novedades publicables, no crees una nota. Si se revierte después de anunciarlo, registra un nuevo aviso con una referencia distinta.

## Formato de la nota

Crear `actualizaciones/<id>.json` en la rama `main` del repositorio de documentación. El nombre del archivo debe coincidir con el campo `id`.

Ejemplo de estructura (datos ficticios, **no subir como actualización real**):

```json
{
  "id": "despliegue-ejemplo",
  "fecha": "2026-12-15",
  "titulo": "Título público de la actualización",
  "produccion_confirmada": true,
  "cambios": [
    {"tipo": "incorporacion", "texto": "Descripción pública de una novedad verificada."},
    {"tipo": "correccion", "texto": "Descripción pública de una corrección verificada."}
  ]
}
```

Formato oficial de NASTY ROLEPLAY: mensaje de texto Markdown, sin embeds, con encabezado fijo, fecha DD.MM.AAAA, apartados separados y firma del equipo de desarrollo.

| Valor JSON | Apartado |
| --- | --- |
| incorporacion | 🟢 **INCORPORACIONES** |
| correccion | 🔴 **CORRECCIONES** |
| ajuste | 🟡 **AJUSTES** |
| optimizacion | 🔵 **OPTIMIZACIONES** |

Los apartados siempre aparecen en ese orden y los cambios de cada apartado conservan su orden original. Se omiten los apartados vacíos. Cada cambio comienza por `›` y se redacta de forma breve y clara en español. En Discord la fecha y firma utilizan el subtexto `-#`; en GitHub se emplea cursiva y saltos de línea de Markdown compatibles con el historial.

El mensaje de texto de un webhook admite hasta 2000 caracteres. Si el anuncio completo supera ese límite, el flujo rechaza la nota antes de publicar para revisar su redacción; no corta ni elimina cambios automáticamente, ni cambia el diseño a embeds. Se conserva la protección contra menciones y las vistas previas de enlaces.

Solo incluir cambios que los jugadores puedan conocer. No incluir IP privadas, secretos, credenciales, vulnerabilidades explotables, logs internos, identificadores de cuentas ni datos personales. La confirmación de producción debe provenir del responsable del despliegue o de una comprobación fiable del proceso de despliegue, no de la compilación.

El flujo se activa con los cambios de notas JSON en main. Regenera la sección de despliegues de CHANGELOG.md, conserva la historia de documentación y envía a Discord un mensaje de texto con el formato oficial. Las notas publicadas son acumulativas: no eliminar ni reutilizar sus archivos. Las correcciones editoriales de notas antiguas no deben tratarse como nuevos despliegues.

## Configuración de Discord

1. Crear un webhook para el canal de actualizaciones en Discord: Ajustes del servidor > Integraciones > Webhooks.
2. Guardar la URL exclusivamente como secreto de Actions del repositorio de documentación, con el nombre `DISCORD_UPDATES_WEBHOOK`. No incluirla en archivos, commits, mensajes ni capturas.
3. En Actions, abrir **Publicar actualizaciones de NASTY ROLEPLAY** y ejecutar **Run workflow** con `solo_simulacion` activado y `prueba_discord` desactivado. Esta ejecución no envía mensajes ni modifica archivos.
4. Después de verificar la simulación, ejecutar otra vez con `solo_simulacion` y `prueba_discord` activados. Envía un mensaje con el formato oficial marcado explícitamente como PRUEBA TÉCNICA (sin despliegue), sin modificar el historial ni registrar un despliegue. Usar solo cuando se desee verificar la entrega al canal configurado.
5. Para publicar notas pendientes de verdad, desactivar ambas casillas. Los pushes de nuevas notas se procesan automáticamente.

El mensaje de prueba permite verificar la conexión. La primera nota real permitirá verificar también el ciclo completo de historial y recibo. Si falta el secreto, el historial puede actualizarse pero el anuncio no se enviará; configurar el secreto y ejecutar el flujo con `solo_simulacion` desactivado para publicar los pendientes.

## Evitar anuncios duplicados

El publicador registra un recibo por identificador en `actualizaciones/.discord/`. Los recibos enviados incluyen el identificador de mensaje devuelto por Discord. Un recibo en estado enviando significa que la entrega no está conciliada: no se reenvía automáticamente.

En ese caso, revisar el canal. Si se recibió el mensaje, registrar el recibo como enviado con el ID real del mensaje; si se confirma que no se recibió, eliminar únicamente ese recibo pendiente y ejecutar el flujo manualmente sin simulación. Nunca borrar recibos enviados ni reintentar a ciegas.

## Integración futura con despliegues

Actualmente el evento es la publicación de una nota de producción confirmada en este repositorio. Para automatizar desde el proceso de despliegue, añadir posteriormente un paso de publicación que se ejecute solo al finalizar correctamente el despliegue y sus comprobaciones posteriores. Debe crear la nota mediante una credencial de alcance limitado al repositorio de documentación; no se necesita compartir las credenciales de producción con este repositorio. Si se usa un token que no dispara el evento push de Actions, activar explícitamente el workflow mediante la API con los permisos adecuados.

No se ha conectado este flujo a ningún proceso privado de despliegue. La prueba de Discord es independiente y no requiere tocar producción.

[Volver a documentación](../README.md)
