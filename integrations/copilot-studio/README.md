# Entrega del asistente de INTEPLAST

El botón **Asistente** de la web abre el agente corporativo en Teams o Microsoft 365 Copilot. Cada consulta de una pieza o cota utiliza las herramientas de lectura de la API de INTEPLAST. La API lee PostgreSQL y comprueba la identidad del usuario. La edición y la importación de datos se realizan en la aplicación.

Esta carpeta contiene la [solución inicial para importar](InteplastAsistente.zip) y su [código fuente](agent). Incluye instrucciones para consultar el valor vigente en cada turno, pedir aclaraciones cuando hay varias mediciones y enlazar la ficha. Las cuatro herramientas se vinculan al conector del cliente durante la instalación. El ZIP se puede preparar sin credenciales. La aceptación en Microsoft se realiza con el tenant, la red y dos cuentas de INTEPLAST.

## 1. Preparar la red y las identidades

| Responsable | Configuración | Cómo comprobarla |
| --- | --- | --- |
| IT de INTEPLAST | Elegir un entorno corporativo de Power Platform con capacidad para publicar el agente. Asignar la administración del agente, del conector y de los registros Entra a responsables que sigan en la organización. | El segundo administrador puede abrir y mantener los recursos. |
| IT de red | Asignar una dirección HTTPS estable al conector. Si disponen de Azure API Management, conectar su puerta de enlace al DNS y a la red privada del servidor. Publicar las cuatro operaciones GET bajo `/api/v1/copilot/`, conservar la cabecera de autorización del usuario hasta el backend y desactivar la caché de respuestas en esa API. El proxy de la aplicación espera el nombre interno del servidor en la cabecera Host y un certificado de confianza. | El destino resuelve y responde desde la red de la puerta de enlace. El conector debe poder llegar a la puerta de enlace desde el entorno elegido. Con una VNet corporativa ya integrada con Power Platform, IT también puede habilitar la ruta privada directamente. |
| Administrador de Power Platform | Permitir el conector personalizado y su dominio en la política de datos del entorno y compartirlo con el grupo que lo utilizará. | Desde la pestaña **Probar** del conector, un usuario autorizado puede ejecutar una operación. |
| Administrador de Entra | Registrar una API de un solo tenant con tokens v2, URI `api://<id-aplicacion-api>` y ámbito delegado `Catalog.Read`. Registrar el cliente OAuth del conector, concederle ese permiso, registrar como URL web de retorno la que genere el conector y gestionar su credencial y renovación en Microsoft. | La conexión de cada usuario solicita el permiso de lectura de esa API. La cuenta debe estar activa en INTEPLAST y vinculada al iniciar sesión con Microsoft en la web. |

[Redes privadas de Power Platform](https://learn.microsoft.com/en-us/microsoft-copilot-studio/admin-network-isolation-vnet) · [Conexión de API Management a redes privadas](https://learn.microsoft.com/en-us/azure/api-management/virtual-network-concepts) · [Conectores y autenticación delegada](https://learn.microsoft.com/en-us/microsoft-copilot-studio/advanced-custom-connector-on-behalf-of)

El conector suministrado envía un token OAuth delegado. Si la puerta de enlace exige además una clave de suscripción, IT debe acordar y configurar la autenticación de ese tramo. Comprobar que una lectura con token llega al backend con la identidad del usuario y que una llamada anónima queda denegada.

## 2. Desplegar y comprobar la aplicación

Usar el [procedimiento de despliegue](../../docs/despliegue-servidor.md#desplegar-desde-el-pc) con la versión que incorpora el conector. En la configuración privada de la instalación, `MICROSOFT_TENANT_ID` identifica el directorio, `COPILOT_API_CLIENT_ID` la API, `COPILOT_CONNECTOR_CLIENT_ID` el cliente OAuth y `COPILOT_API_ORIGIN` el origen HTTPS estable visible desde el conector (solo esquema y host, con puerto si corresponde). `FRONTEND_HOST` debe llevar a la web que abren los trabajadores para consultar las fuentes. En el despliegue de servidor su valor sale de `DOMAIN`.

Desde la red interna, consultar `GET /api/v1/copilot/search_catalog?query=prueba` sin credenciales. El backend debe devolver **401** y `WWW-Authenticate: Bearer`. Un **404** y la ausencia de las rutas en `/api/v1/openapi.json` indican que el backend servido carece de esa versión. Repetir la petición por la ruta corporativa hasta el backend. Si solo falla esta última, revisar el encaminamiento, la cabecera Host y los registros de la puerta de enlace.

En **Admin → Copilot Studio → Descargar OpenAPI**, guardar el Swagger 2.0 generado por esa instalación. Incluye la dirección y el ámbito de lectura de su propio tenant. La cuenta administradora puede ver en ese diálogo los parámetros que faltan.

El despliegue ejecuta la [comprobación de las cuatro rutas](test-api.ps1) desde el PC. También se puede repetir por separado desde la raíz con `./integrations/copilot-studio/test-api.ps1 -Origin https://servidor.inteplast.example`, sustituyendo el origen por el de la web interna. La ruta externa de producción solo necesita exponer las cuatro lecturas. El esquema OpenAPI y el diálogo de administración pueden seguir dentro de la red.

## 3. Instalar el agente y vincular sus herramientas

1. En el entorno de desarrollo de INTEPLAST, crear el conector personalizado a partir del Swagger en una solución propia. Seleccionar OAuth 2.0 con Microsoft Entra, el cliente registrado, su credencial, el recurso de la API y su ámbito delegado. Completar en Entra la URL de retorno que muestre Microsoft. Crear una conexión de usuario y probar `search_catalog` y `read_part` antes de abrir el agente.
2. En **Soluciones → Importar**, elegir `InteplastAsistente.zip`. Es una solución inicial no administrada para que el cliente pueda editarla. Abrir **Asistente INTEPLAST** en Copilot Studio. En **Herramientas → Agregar herramienta → Conector**, añadir las cuatro operaciones de su conector. Usar **credenciales del usuario final**. Verificar que la herramienta de lectura de pieza admite pieza, cota, revisión, cavidad y muestra, y que puede devolver filas y estadísticas.
3. En **Seguridad**, comprobar la autenticación con Microsoft. En **Probar**, consultar una pieza existente de prueba. En el detalle de actividad debe aparecer una llamada a una herramienta con datos y un enlace a la ficha.
4. Publicar el agente, conectar el canal **Teams y Microsoft 365 Copilot**, compartirlo con el grupo del cliente y copiar el enlace desde **Disponibilidad**. Configurar ese enlace como `COPILOT_AGENT_URL` en la instalación y recrear el servicio backend para que lea su entorno. Al abrir la web, **Asistente** abre el canal corporativo en otra pestaña. El proveedor local `ASSISTANT_ENABLED` puede permanecer desactivado.
5. Para promover a producción, exportar la solución del conector y después la del agente de INTEPLAST con sus herramientas y referencias de conexión. En destino, importar primero el conector, completar credenciales y permisos, enlazar las referencias y publicar. Conservar esas soluciones como base de las siguientes versiones. El ZIP inicial sirve para el primer aprovisionamiento.

[Crear herramientas de conector](https://learn.microsoft.com/en-us/microsoft-copilot-studio/advanced-connectors) · [Publicar en Teams y Microsoft 365](https://learn.microsoft.com/en-us/microsoft-copilot-studio/publication-add-bot-to-microsoft-teams) · [Trasladar agentes entre entornos](https://learn.microsoft.com/en-us/microsoft-copilot-studio/authoring-solutions-import-export)

## 4. Aceptación y soporte

El 04/12/2026 se comprobó en una base PostgreSQL aislada que la misma consulta autenticada devolvía 3,95 y después 3,97 al confirmar la sustitución de una medición de prueba. Otra prueba cambió la cota vinculada a un feature mediante las rutas de edición de la web y verificó la segunda lectura. El paquete se generó y desempaquetó con Power Platform CLI. Queda por comprobar la red, el consentimiento del usuario y la conversación publicada en el tenant del cliente.

1. Con una cuenta autorizada, preguntar por el valor medido de una cota en una pieza de prueba. Especificar revisión, cavidad, muestreo y serie si hay varias. Comprobar valor, unidad y enlace contra la ficha.
2. Guardar un cambio con el procedimiento admitido por la aplicación para ese dato. Para una medición importada, confirmar una importación de sustitución en el mismo contexto. Para una asociación cota–feature, editar el vínculo desde la ficha. Repetir la misma pregunta en la misma conversación. Verificar una **segunda llamada a la herramienta** y contrastar el nuevo resultado con la web.
3. Repetir la lectura desde el botón **Asistente** con una segunda cuenta autorizada. Probar también una cuenta de prueba sin acceso al catálogo. La API debe denegarle los datos aunque esa cuenta pueda abrir el chat. Registrar fecha, entorno, operación, estado HTTP y el identificador de conversación para soporte.

| Síntoma | Dónde mirar |
| --- | --- |
| `DataLossPreventionViolation` | Política del entorno y clasificación del conector o del dominio en Power Platform. |
| Error de URL o de conexión | Probar el mismo destino desde la puerta de enlace y revisar DNS, TLS y el registro de acceso. El mensaje de Copilot por sí solo no identifica la causa exacta. |
| 401 en la lectura autenticada | Destino del token, tenant, caducidad y transmisión de la cabecera Authorization hasta la API. |
| 403 del backend | Cliente OAuth permitido, permiso delegado y cuenta corporativa vinculada y activa en INTEPLAST. |
| 503 del backend | Configuración de Entra de la instalación y salida HTTPS del servidor al servicio de claves de Microsoft. |
| El chat conserva el valor anterior | Inspeccionar si volvió a ejecutar `read_part`, con qué revisión, muestra, cavidad y snapshot. Contrastar el cuerpo de la respuesta con la ficha y revisar la caché de la puerta de enlace. |

## Reconstruir la solución inicial

Desde la raíz del repositorio con Microsoft Power Platform CLI 2.16.1, ejecutar el siguiente comando. La salida es `out/copilot/InteplastAsistente.zip`. La instalación en el tenant es un paso independiente.

```powershell
pac copilot pack --project-dir integrations/copilot-studio/agent --publisher-prefix inte --solution-name InteplastAsistente --output-path out/copilot
```

[Referencia de la CLI de Microsoft](https://learn.microsoft.com/en-us/power-platform/developer/cli/reference/copilot#pac-copilot-pack)
