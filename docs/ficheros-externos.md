# Archivos originales externos y visores

Implementado y comprobado el **2026-09-15**. La aplicación puede vincular archivos que ya
existen en una carpeta accesible al backend. Se guardan sus metadatos y su referencia; los
originales se leen cuando se abre el visor o se descarga. Las subidas siguen disponibles.

**Revisión documental del 26/10/2026:** contrato contrastado con el código actual, incluida
la integración SharePoint del 22/10. No se ha accedido a Microsoft ni se han ejecutado
pruebas en esta pasada. Los resultados fechados más abajo se conservan como históricos.
Esta ficha concentra origen, acceso, selección y visores de archivos; el diseño de las
pantallas está en [interfaz.md](interfaz.md), las portadas en [portadas-cad.md](portadas-cad.md)
y la conversión de modelos grandes en [vistas-3d.md](vistas-3d.md).

## Uso en la ficha de pieza

Desde el 22/09/2026 los archivos pertenecen a la **pieza** y se gestionan en su ficha
(`/parts/{id}`). La ficha del feature ya no muestra ni edita archivos.

1. **Catálogo → Nueva pieza**, o **Editar pieza** en una pieza existente. El botón de carpeta
   abre el selector de Windows en modo local, en la raíz configurada (`ASSETS_HOST_PATH`),
   o el navegador web de carpetas en modo SharePoint. Al elegir la
   carpeta se proponen CAD, escaneo, molde y plano por ruta, extensión y nombre, sin leer su
   contenido. En una pieza nueva se proponen también título y código; en una existente se
   conservan los que ya tiene.
2. Al editar **Archivos**, cada fila muestra el tipo detectado como etiqueta fija, el botón de carpeta
   para sustituir el archivo de esa fila y la papelera para quitarlo de la lista.
   **Añadir fichero**
   incorpora más archivos, y CAD, Escaneo, Molde y Plano 2D aparecen aunque estén vacíos.
   Solo se admiten archivos dentro de la carpeta de la pieza. El tipo se propone por la
   extensión: PDF → plano; STEP/STP/IGES → molde si la ruta contiene «molde», «mold» o
   «mould», y CAD en otro caso; STL/OBJ/PLY/GLB/GLTF → escaneo; MFR/MPI → Moldflow; el
   resto → documento. Al sustituir un archivo desde su fila, se conserva el tipo.
3. **Guardar** guarda cabecera y archivos en una sola operación (`PUT /parts/{id}`);
   **Cancelar** los descarta. Cabecera y archivos no tienen autoguardado; los vínculos con
   features de una pieza existente sí se guardan al modificarlos. Si cambió la carpeta,
   la interfaz inicia una lectura después de guardar. **Crear pieza** registra primero
   la ficha y después solicita esa lectura: un fallo de importación conserva la pieza creada.
4. En consulta, el tipo de adjunto abre su página (`/parts/{id}/fichero/{fileId}`), donde
   aparece el nombre del fichero. El icono de descarga de la fila permite bajar el original.

La página del archivo elige el [visor compatible](#visores-de-archivos) o propone descargar
el original. La descarga nunca se sustituye por el GLB derivado.

Quitar un archivo de la lista o elegir otro no borra ni modifica el original. Elegir de nuevo
el mismo archivo **local**, con la misma fecha y tamaño, reutiliza su registro; si cambió, se registra
como un documento nuevo y el anterior se conserva asociado a la pieza como evidencia. Si un
original local desaparece o cambia, el servidor se niega a servirlo y el visor muestra el error;
se corrige eligiendo de nuevo el archivo en **Editar pieza**.
SharePoint reutiliza el documento por ruta y sirve su versión actual sin revinculación
([diferencias entre modos](#sharepoint-microsoft-graph)).

Al vincular una pieza a un feature por primera vez, sus archivos principales se copian como
adjuntos del feature, sin copiar bytes. No se muestran en la ficha del feature: los usan la
portada CAD y el acceso al plano desde las cotas, y no se actualizan si después cambian los
archivos de la pieza ([limitación](portadas-cad.md#origen-del-cad-de-la-portada)).

La página antigua `/features/{id}/fichero/{assetId}` sigue respondiendo para enlaces
guardados, con **Volver a vincular** para originales locales, pero la interfaz ya no enlaza a
ella. Si el adjunto carece de archivo, remite a la ficha de pieza y la enlaza cuando se conoce. La
actualización explícita de un documento compartido sigue disponible en
`PUT /files/{id}/reference` para integraciones; se rechaza si el documento ya es evidencia
de una pieza.

La cabecera puede usar una [portada creada desde el STEP](portadas-cad.md), con superficies
marcadas en rojo. El marcado se guarda en la aplicación y mantiene intacto el original.

## Visores de archivos

La selección se implementa en [`viewers.ts`](../frontend/src/components/Features/viewers.ts)
y en la ruta `/parts/{id}/fichero/{fileId}`. Se mantienen las rutas antiguas de adjuntos
del feature para enlaces guardados. Al entrar en el visor de un adjunto externo se
comprueba su disponibilidad. Durante la lectura se renueva el enlace temporal cada
cinco minutos. La comprobación de estado se repite al volver a abrir el adjunto.

| Archivo | Comportamiento implementado |
|---|---|
| PDF (`application/pdf`) | `DrawingSearch` y `PdfViewer` ofrecen el buscador de cotas y el visor PDF.js. En los planos hay dos iconos de SharePoint pendientes de conectar, uno para la carpeta del plano y otro para el histórico. El original se descarga desde la fila de la pieza |
| CSV, XLS, XLSX | `SourceTableViewer`: celdas en solo lectura, búsqueda y localizador de origen. Las fórmulas muestran su resultado guardado si existe; no se recalculan ni se ejecutan macros |
| Imágenes JPEG, PNG, GIF, WebP, AVIF y BMP | Imagen en la página; SVG se descarga |
| STL, GLB/GLTF, OBJ, PLY | `ModelViewer` con three.js; carga directa hasta 50 MiB |
| STEP/STP, IGES/IGS, BREP | `ModelViewer` con `occt-import-js`/OpenCascade WASM; teselación en el navegador hasta 50 MiB |
| STL y STEP/STP de más de 50 MiB | `WebModelViewer` solicita un [GLB al servidor](vistas-3d.md); máximo de entrada 512 MiB |
| CAD de molde y Moldflow | La ficha abre la carpeta devuelta por Graph con los permisos del usuario. Junto al botón de carpeta está la descarga del original vinculado. El lápiz edita una captura opcional y la consulta muestra la imagen guardada. El CAD de molde prescinde del visor 3D. |
| Otros formatos 3D grandes o sin lector (SolidWorks, CATIA, DWG/DXF…) | **Descargar original** para abrirlo en su aplicación |

**Trackball**, el control predeterminado, gira al arrastrar con la rueda pulsada. El
centro inicial es el centroide de volumen de la pieza. En mallas abiertas o inconsistentes
se usa el centro de la caja que la envuelve. Un clic breve con la rueda sobre la superficie
elige otro centro de giro. Ajustes de usuario guarda en cada cuenta
esta opción, la proyección (ortográfica por defecto o perspectiva de 45°), los controles
y el sentido de la rueda. **Clásico** usa `ArcballControls` de Three.js. En este perfil, el
arrastre izquierdo gira y el central o derecho desplaza. Estas preferencias se
aplican a los visores interactivos. Las miniaturas automáticas usan ortográfica.
Rodar hacia la pantalla acerca la zona bajo el cursor y hacia el usuario la aleja. Ctrl más
arrastre con la rueda pulsada desplaza la vista, al igual que el arrastre derecho.
En el editor, cada clic izquierdo marca o desmarca una cara. **Encuadrar** recupera la
vista y el centro iniciales. Los módulos se cargan de forma diferida; generar una portada STEP que falta en el
catálogo también puede cargar three.js y el worker de CAD, sin abrir un visor manualmente.
No existe integración con programas del escritorio: los archivos sin visor se descargan.

En PDF, la rueda amplía alrededor del cursor y el arrastre izquierdo desplaza el plano
sin mover la página web. Se ofrecen acercar, alejar y encuadrar; los controles de página
solo aparecen cuando hay varias. Con el visor enfocado, las flechas desplazan, `+`/`-`
amplían o reducen y `0` encuadra. PDF.js y su worker se sirven desde la aplicación.
Al ampliar se vuelve a renderizar, conservando la imagen anterior y limitando el canvas
a **16 megapíxeles**. No hay selección de texto ni edición de anotaciones en el canvas.
La búsqueda de cotas y las propuestas OCR pertenecen a `DrawingSearch` y al índice del
backend; su presentación está en [Consulta del plano](interfaz.md#consulta-del-plano).

La vista tabular usa `GET /files/{id}/table`. Admite archivos de hasta **16 MiB**, con
límites de **20.000 filas, 512 columnas y 500.000 celdas**; el XLSX descomprimido tiene
además un límite de 64 MiB. Es una lectura de valores y coordenadas, no una reproducción
del formato de Excel. XLSM no tiene visor tabular. Al abrir un valor fijado en la gráfica,
la ruta conserva archivo, hoja/fila/celda, cavidad y valor para localizar su procedencia.

## Configuración local con Docker

En el equipo de desarrollo de Eduard ya está configurado `.env`, excluido de Git, para
la carpeta `Exemples` indicada en [CLAUDE.md](../CLAUDE.md): una subcarpeta por feature y,
dentro, una por pieza. Esto utiliza la copia local sincronizada por OneDrive y no inicia
sesión en Microsoft. La alternativa que lee el mismo conjunto desde SharePoint se activa con
una variable: ver [SharePoint](#sharepoint-microsoft-graph).

Cada pieza guarda su `folder_path` relativo al origen, y sus archivos deben estar dentro de
esa carpeta; el selector de Windows se abre en la raíz configurada. Código, nombre, carpeta y
archivos pertenecen a la pieza y se comparten entre los features vinculados.

El 2026-09-17 se amplió el montaje desde `Exemples/3212 Pump Housing` a `Exemples`.
Los cuatro documentos existentes se actualizaron añadiendo `3212 Pump Housing/` a sus rutas
y recalculando sus claves de deduplicación; conservaron UUID, versión y vínculos. La pieza 3212
quedó asociada a esa subcarpeta. Se verificó la disponibilidad de los cuatro originales y se
guardó una copia previa de la BD y `.env` fuera del repositorio. En otra instalación que cambie
su carpeta raíz, también hay que adaptar las rutas relativas existentes.

El 2026-10-21 INTEPLAST reorganizó `Exemples` por feature y movió las cuatro piezas a
`Exemples/0- Bolt Eye`. Se cambió solo `ASSETS_HOST_PATH` a esa carpeta, conservando
`ASSETS_SOURCE_ID`: las rutas relativas guardadas (`3212 Pump Housing/…`) y la detección del
piloto por carpeta siguen siendo válidas sin migrar la BD. Los originales vinculados conservan
tamaño y fecha de modificación tras el traslado (comprobado en Windows; falta confirmarlo en la
aplicación al recrear el backend). Con esta raíz, el selector solo alcanza las piezas del Bolt Eye;
incorporar los demás features exigirá decidir otra raíz y migrar esas rutas relativas.

**El 2026-10-22 la raíz pasa a `Exemples`**, donde están todos los features. Se copió la BD y
`.env` en `C:\Users\eduard.almar\inteplast-backups\`, se cambió `ASSETS_HOST_PATH`, se recreó
el backend y se ejecutó `python -m app.rebase_source "0- Bolt Eye" --apply`. El script
antepone el prefijo a todas las rutas del conjunto `ASSETS_SOURCE_ID` y recalcula sus claves
de deduplicación: 284 documentos, 2 piezas (`0- Bolt Eye/3212 Pump Housing`,
`0- Bolt Eye/3197 Pot`) y 172 importaciones de mediciones. Conserva UUID, versiones y
vínculos. Sin `--apply` solo comprueba; también se niega a aplicar dos veces el mismo
prefijo o si alguna ruta nueva no existe bajo la raíz montada. Tras aplicarlo, los 284
originales seguían disponibles y el plano del 3212 se descargaba con sus 1.487.728 bytes.
El piloto se reconoce por el código `3212` y el **nombre** de la carpeta (`app/pilot.py`),
no por su ruta completa: mover la raíz ya no lo desactiva. Otra instalación que suba su raíz
un nivel debe ejecutar el mismo script con su prefijo.

En otro equipo, crear `.env` a partir de [.env.example](../.env.example), sin sobrescribir una
configuración existente. Descomentar el bloque de originales externos y ajustar:

| Variable | Qué representa |
|---|---|
| `ASSETS_HOST_PATH` | Carpeta común de las piezas, fuera del repo. En Windows usar `/`, por ejemplo `C:/datos/Exemples` |
| `ASSETS_SOURCE_ID` | Nombre estable del conjunto de datos, independiente de la ruta del PC |
| `ASSETS_SOURCE_NAME` | Nombre que muestra el selector |
| `COMPOSE_FILE`, `COMPOSE_PATH_SEPARATOR` | Activan `compose.yml`, `compose.override.yml` y `compose.assets.yml`; conservar los valores del ejemplo |

Desde la raíz:

```powershell
docker compose up -d --build db prestart backend mailcatcher
npm.cmd run dev
```

El mismo comando funciona en PowerShell y Bash. `docker compose watch backend`, `exec` y
`up` leen automáticamente `.env`, también en una terminal nueva; no se necesitan variables
exportadas ni un lanzador especial. Si el bloque de originales queda comentado, la aplicación
arranca con subidas y el selector indica que no hay origen configurado.

### Migración desde `.env.local`

La configuración se unifica en `.env` desde el **2026-09-16**. En una instalación existente:

1. Conservar una copia privada de `.env` y `.env.local` antes de actualizar el repositorio.
2. Incorporar a `.env` las variables de `.env.local`, conservando sus valores y evitando
   claves duplicadas. **No cambiar `ASSETS_SOURCE_ID`**: lo usan los documentos ya vinculados.
3. Archivar `.env.local` fuera del repositorio; deja de ser un fichero activo de configuración.
4. Detener el `watch` anterior con Ctrl+C y arrancar `docker compose watch backend`.

`.env` ya no se versiona y `.env.example` contiene únicamente valores de ejemplo. No copiar la
plantilla sobre una instalación existente. Los antiguos `scripts/compose.*` quedan como alias
compatibles que leen ese mismo `.env`. La configuración del equipo de Eduard ya está migrada.

### Montaje y backend nativo

`compose.assets.yml` monta únicamente la carpeta elegida en `/external-assets`, con
`read_only: true` y `create_host_path: false`. La aplicación no escribe, renombra ni borra los
originales. No combinar este Compose con `compose.test.yml`: las pruebas usan archivos sintéticos
en almacenamiento temporal. En un backend Python nativo, configurar directamente `ASSETS_ROOT`
con la ruta local y los mismos `ASSETS_SOURCE_ID`/`ASSETS_SOURCE_NAME`; el montaje de Compose no
se aplica a procesos Python externos a Docker. Para imponer solo lectura allí, usar permisos del SO.

### OneDrive y cambios de ubicación

- Los archivos que se van a abrir deben estar **disponibles localmente**. Comprobar los
  atributos de OneDrive antes de leerlos; no descargar recursivamente el proyecto.
- Listar o vincular consulta metadatos, sin leer el contenido. En Windows nativo se rechazan
  los atributos de archivo solo en la nube. **Docker Linux no expone necesariamente esos
  atributos**: no garantiza detectar un placeholder antes de que Windows intente descargarlo.
- Si cambia solo la ubicación de la carpeta raíz, ajustar `ASSETS_HOST_PATH` y recrear el
  backend, conservando `ASSETS_SOURCE_ID` y la estructura interna.
- Si se renombra o mueve un archivo dentro de la carpeta, esta integración local requiere
  **Volver a vincular**. No identifica automáticamente el nuevo nombre.
- Si se conecta otro conjunto de datos, darle otro `ASSETS_SOURCE_ID`. Las referencias antiguas
  se mostrarán inaccesibles en vez de resolver silenciosamente una ruta de otro conjunto.

## Modelo y API

```text
FeatureAsset.file_id → StoredFile.id → adaptador del origen → contenido
                                      upload: /app/uploads/{id}
                                      local: ASSETS_ROOT + ruta relativa
```

`StoredFile` conserva su nombre y sus UUID anteriores, pero ahora representa un documento con
origen `upload` o `local`; este último representa la ruta del conjunto tanto en modo local
como en SharePoint. El visor y la ficha siguen usando `file_id`; no reciben rutas absolutas
del PC. [file_sources.py](../backend/app/file_sources.py) concentra la resolución de contenido.

Campos nuevos: `source`, `source_key`, `source_path`, `source_version`, `version`, `revision`
y `reference_key`. `reference_key` deduplica conjunto/ruta/estado mediante SHA-256 **de esos
metadatos**. `version` es un UUID que cambia al volver a vincular e invalida enlaces firmados
anteriores; `expected_version` evita sobrescribir una vinculación concurrente.

**La revisión local no es un archivo histórico.** `source_version` compara fecha de modificación
en nanosegundos y tamaño. Detecta cambios normales y bloquea la lectura hasta revisarlos, pero no
detecta una modificación que conserve ambos metadatos. No calcula un hash del contenido al
vincular ni conserva los bytes de revisiones anteriores. La etiqueta `revision` la introduce
el usuario; no se infiere una revisión de ingeniería a partir de cualquier fecha del nombre.

Rutas autenticadas, bajo `/api/v1`:

| Método y ruta | Función |
|---|---|
| `GET /files/source?path=…&skip=0&limit=50` | Listar una carpeta, sin recursión; máximo 200 elementos por página |
| `POST /files/reference` | Registrar/reutilizar `{path, revision?}` sin subir bytes |
| `PUT /files/{id}/reference` | Volver a vincular con `{path, revision?, expected_version}` |
| `GET /files/{id}/status` | Estado y ruta relativa; nunca la raíz del equipo |
| `GET /files/{id}/table` | Valores originales CSV/XLS/XLSX en solo lectura, con los límites del visor tabular |
| `GET /files/{id}/access-url` | Enlace temporal para el visor o para descargar con `download=true` |
| `GET /files/{id}` | Contenido autorizado; admite peticiones de rangos de bytes del PDF |
| `DELETE /files/{id}` | Borrar el registro y su caché; rechaza documentos conservados como evidencia de una pieza. Solo borra bytes originales si el origen es una subida |

Se rechazan rutas absolutas, `..`, enlaces simbólicos y archivos especiales. Todos los usuarios
activos de esta base colaborativa pueden leer el origen local configurado y vincular archivos;
no hay permisos locales por documento. En SharePoint se aplican además los permisos delegados
descritos debajo. Un UUID solo no autoriza una descarga.

La migración `a62f58d4e930` asigna `source=upload` a registros anteriores y mantiene sus enlaces.
Su downgrade se rechaza mientras existan referencias externas. Hacer copia de BD antes de
actualizar y conservar `.env` por separado. El backup de la app **no incluye** los originales
externos; su conservación corresponde al almacenamiento que los contiene.

## SharePoint (Microsoft Graph)

Implementado el **2026-10-22** y probado con Graph y MSAL simulados. El **30/10/2026** Eduard
confirmó el primer login real correcto con su cuenta de Eurecat, tras darla de alta como
usuario activo de la app, sin rol de administrador. La instalación está en modo SharePoint.
**El 09/11/2026 Eduard confirma el retorno automático**: la URI Web de `localhost` está
registrada en Entra y en `MICROSOFT_REDIRECT_URI`, y entró en la app con su cuenta de Eurecat
sin Postman ni copiar y pegar ([próximos pasos](proximos-pasos.md#login-de-microsoft-sin-copiar-y-pegar-hecho-09112026)).
**La lectura de archivos reales mediante Graph quedó comprobada el 12/11/2026.** Se vieron
metadatos y listados con `200 OK` en los registros, y dos STEP descargados en la caché con el
mismo tamaño que los originales ([evidencia](proximos-pasos.md#login-de-microsoft-sin-copiar-y-pegar-hecho-09112026)).
Con `SHAREPOINT_DRIVE_ID` vacío, la prueba usa el OneDrive de quien inicia sesión, no una
biblioteca de INTEPLAST.

El mismo conjunto de datos se puede leer desde la carpeta local o desde OneDrive/SharePoint.
Se elige con **una sola variable**, `SHAREPOINT_ENABLED` (`false` por defecto). Las dos
fuentes usan las **mismas rutas relativas** (`0- Bolt Eye/3212 Pump Housing/…`), así que la
misma BD sirve para ambas y se puede cambiar de una a otra sin migrar nada. El modo local no
cambia de comportamiento.

### Cómo funciona

- **Inicio de sesión: cada usuario con su cuenta de empresa**, una vez. Es el patrón que
  recomienda Microsoft para una web que inicia sesión y llama a Graph
  ([web app que llama a APIs](https://learn.microsoft.com/en-us/entra/identity-platform/scenario-web-app-call-api-app-configuration)):
  OpenID Connect con código de autorización y PKCE, mediante **MSAL Python** como cliente
  confidencial (App ID + secret). El backend canjea el código; los tokens de Microsoft no
  llegan al navegador, que sigue recibiendo el token propio de la aplicación.
- **Una caché de tokens MSAL por usuario**, cifrada (Fernet con clave derivada de
  `SECRET_KEY`) en la tabla `microsoftaccount`. Graph se llama con
  `acquire_token_silent_with_error`, que intenta renovar el acceso con la sesión Microsoft
  ([tokens de renovación](https://learn.microsoft.com/en-us/entra/identity-platform/refresh-tokens)).
  Cada proceso consulta esa fila al pedir un token. PostgreSQL serializa las
  renovaciones de la misma cuenta con los cambios de inicio y cierre de sesión.
  Si Microsoft exige iniciar sesión otra vez, la API devuelve 401 y la web vuelve al login.
- **Permisos de cada persona**: se lee con los permisos delegados del usuario, así que
  Microsoft aplica sus propios permisos. Un elemento sin permiso devuelve 409 con mensaje (no
  403, que cerraría la sesión de la web).
- **Quién puede entrar**: sigue el alta desde Admin. Solo entra quien tenga un usuario activo
  con el mismo correo (`preferred_username`), y de la organización configurada
  (`MICROSOFT_TENANT_ID`). La cuenta queda ligada por su `oid`. En este modo el login con
  contraseña está desactivado; cerrar sesión borra también los tokens de Microsoft.
- **Administradores.** También entran con Microsoft. El rol `is_superuser` da acceso a
  **Admin → Add User**, donde basta el correo corporativo para crear un usuario normal y
  activo. SharePoint aplica sus propios permisos al abrir los originales.
  [Designación del primer administrador y traspaso al cliente](despliegue-servidor.md#primer-administrador-de-inteplast).
- **Lectura** (`app/sharepoint.py`): direcciones por ruta desde `SHAREPOINT_ROOT_PATH`, con cada
  segmento codificado según las [reglas de Graph](https://learn.microsoft.com/en-us/graph/onedrive-addressing-driveitems).
  Los errores 429 y 500/502/503/504 se reintentan respetando `Retry-After`
  ([guía de limitaciones](https://learn.microsoft.com/en-us/graph/throttling)). Los contenidos
  se descargan una vez por versión (`cTag`, o `eTag`/fecha si falta, junto al tamaño) desde la URL preautenticada de Graph, sin cabecera
  de autorización ([descarga](https://learn.microsoft.com/en-us/graph/api/driveitem-get-content)),
  a `uploads/sharepoint/`. Se conserva solo la última versión de cada elemento.
- **Siempre la última versión**: un cambio en SharePoint no exige volver a vincular. Hay un
  documento por ruta (`StoredFile` se reutiliza). Las vistas 3D, el índice del plano y el
  estudio del piloto usan la versión actual como clave y se regeneran al solicitarse de nuevo.
  No hay vigilancia de cambios: las mediciones importadas requieren **Actualizar datos**.
  La miniatura de pieza también se invalida al consultar la versión actual del CAD
  ([portadas](portadas-cad.md#cambios-remotos-y-miniatura-de-pieza)).
- **Trabajos en segundo plano** (vistas 3D, índice del plano, estudio del 3212): leen
  SharePoint con la cuenta de quien los pidió (`FilePreview.requested_by` y `_source_user` en
  `EvidenceJob`). El estudio copia a una carpeta temporal solo los CSV/XLS/PPTX/PDF/TXT de
  `4- Metrologia` y `5- Retoques de molde`, como hace el lector local.
- **Selector**: el diálogo de Windows solo alcanza la carpeta local. Con SharePoint, Nueva
  pieza, Añadir fichero y Vincular archivo abren un navegador de carpetas dentro de la web
  (`Common/SourceBrowser.tsx`) sobre `GET /files/source`. Añadir fichero se abre en la carpeta
  de la pieza.
- **Vínculos entre modos**: un vínculo creado con SharePoint guarda una versión `sp:…`. En modo
  local se lee sin comprobar versión, porque no hay sello local con el que compararla; los
  vínculos creados en local conservan su detección de cambios.
  Desde el 30/10/2026, el índice del plano y la portada de pieza usan una identidad que incluye
  el origen activo y la versión del archivo servido, no solo la guardada al vincularlo.
  Volver a local invalida los derivados de SharePoint aunque el vínculo siga llevando `sp:…`;
  modificar después esa copia local vuelve a invalidarlos.

### Configuración

En `.env` (plantilla en `.env.example`; Compose las pasa al backend):

| Variable | Configuración documentada el 22/10/2026 |
|---|---|
| `SHAREPOINT_ENABLED` | `false` (local) / `true` (SharePoint) |
| `SHAREPOINT_ROOT_PATH` | `Escritorio/proyectos/11. inteplast/Exemples`, dentro de la unidad |
| `SHAREPOINT_DRIVE_ID` | Unidad inicial. Vacío usa el OneDrive del usuario conectado. La carpeta guardada desde Admin tiene prioridad. |
| `MICROSOFT_TENANT_ID`, `MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET` | App registrada por informática de Eurecat (25/09/2026). La nota inicial indicaba unos 60 días de vigencia del secret; verificar su caducidad efectiva en el registro antes de activar |
| `MICROSOFT_REDIRECT_URI` | `http://localhost:8000/api/v1/login/microsoft/callback`, plataforma Web, retorno automático (09/11/2026). Antes, `https://oauth.pstmn.io/v1/browser-callback` (Postman, copiar y pegar) |
| `MICROSOFT_SCOPES` | `https://graph.microsoft.com/.default`: los permisos ya concedidos a la app |

Mantener el bloque de originales locales con el mismo `ASSETS_SOURCE_ID`: identifica el
conjunto de datos en ambos modos.

**Redirect URI.** Con la de Postman, la web abre Microsoft en otra pestaña y el usuario pega
la dirección final (`?code=…&state=…`) en la pantalla de login. Con
`http://localhost:8000/api/v1/login/microsoft/callback` registrada como Web y puesta en
`MICROSOFT_REDIRECT_URI` (así desde el 09/11/2026), Microsoft envía la respuesta al backend por
`form_post` y el login es automático: el backend redirige a `/login?microsoft=<ticket>`, un ticket de un solo uso válido
2 minutos que la web canjea por su token.

### Activarlo y volver a local

1. En Admin (modo local), crear o editar el usuario con el correo de Microsoft
   (p. ej. `eduard.almar@eurecat.org`), activo y, si procede, superusuario.
2. Poner `SHAREPOINT_ENABLED=true` y recrear el backend: `docker compose up -d backend`
   (si el código cambió, con `--build`). El frontend consulta el modo en
   `GET /login/methods`; recargar la web tras cambiar de modo. No hace falta reconstruirla.
3. En la web: **Entrar con Microsoft** → iniciar sesión → Microsoft devuelve a la app con la
   sesión iniciada. Solo con la URI de Postman: copiar la dirección de su página → pegarla →
   **Continuar**.
4. Para volver a local: `SHAREPOINT_ENABLED=false` y recrear el backend.

### API

| Método y ruta | Función |
|---|---|
| `GET /login/methods` | Público: contraseña o Microsoft, si se pega la dirección y si el origen es SharePoint |
| `POST /login/microsoft/start` | Crea el flujo (estado, nonce y PKCE, guardados cifrados 15 min en `microsoftlogin`) y devuelve la URL de Microsoft |
| `POST /login/microsoft/complete` | `{response_url}` pegada: valida estado y nonce, canjea el código y devuelve el token de la web |
| `POST /login/microsoft/callback` | `form_post` de Microsoft cuando la redirect URI es la API; redirige con un ticket |
| `POST /login/microsoft/ticket` | Canjea el ticket de un solo uso |
| `POST /login/microsoft/logout` | Olvida los tokens de Microsoft del usuario |

Migración `l73a69cfde41`: tablas `microsoftaccount` y `microsoftlogin`, y
`filepreview.requested_by`. Pruebas en `backend/tests/api/routes/test_sharepoint.py` (Graph
con `httpx.MockTransport` y MSAL simulado, sin red) y en `piece-editor.test.cjs` (selector
dentro de la web).

### Límites conocidos

- Se direcciona por ruta: renombrar o mover un archivo en SharePoint rompe su vínculo, como en
  local. Guardar también el ID del elemento permitiría seguirlo.
- La caché de descargas no tiene límite de tamaño más allá de una versión por archivo. La
  primera apertura de un original grande (molde STEP de unos 247 MiB) espera a la descarga completa.
- Las mediciones, cotas y estudios ya importados son datos compartidos de la aplicación.
  Para mostrar la portada automática de una pieza, la app comprueba con Graph la
  versión del CAD. Si Graph deniega la lectura, la ficha omite esa portada aunque
  ya exista el PNG. Las vistas GLB y el índice del plano también comprueban el
  acceso y la versión del original.
- Sin una carpeta seleccionada en Admin ni un `SHAREPOINT_DRIVE_ID` fijo, cada usuario
  busca los originales en su propio OneDrive.

### Cambiar la carpeta desde Admin

En **Catálogo**, cualquier usuario con sesión iniciada puede pulsar **SharePoint** para abrir
la carpeta general de originales en otra pestaña. SharePoint aplica los permisos de su cuenta.

En **Admin**, el botón **SharePoint** aparece a la izquierda de **Añadir usuario**.
El diálogo muestra la carpeta actual y permite pegar otro enlace de OneDrive de empresa
o SharePoint de la organización autorizada. **Comprobar** verifica el acceso a la
carpeta elegida y busca hasta tres carpetas de pieza por su ruta registrada, dando
preferencia a features distintos. La comprobación termina en la carpeta de cada pieza,
por lo que reorganizar su contenido conserva el resultado. Si alguna carpeta de la
muestra falta o requiere permiso, el diálogo muestra su ruta.
**Guardar** activa la carpeta para todo el catálogo. Cada usuario sigue leyendo los
originales con sus propios permisos.

La selección se guarda en PostgreSQL por conjunto de datos, con los identificadores
de unidad y carpeta devueltos por Microsoft. Se aplica a las siguientes consultas y a
los trabajos de preparación. Hasta la primera selección se usa la configuración del
servidor. Si se cambia la estructura interna, hay que revisar los vínculos afectados.

## Integración con INTEPLAST

La **prioridad 1 de la reunión** sigue siendo confirmar con su informática dónde están los
originales y cómo autorizar su lectura: [pregunta A10](preguntas-abiertas.md#a10-acceso-originales).
La app registrada es de Eurecat y no da acceso al entorno de INTEPLAST: allí hará falta su
propio registro (tenant, App ID, secret o certificado, redirect URI) y apuntar
`SHAREPOINT_DRIVE_ID`/`SHAREPOINT_ROOT_PATH` a su biblioteca. Si los permisos son iguales
para todos, se puede valorar acceso de aplicación limitado con
[permisos Selected](https://learn.microsoft.com/en-us/graph/permissions-selected-overview);
el modo implementado es delegado, con los permisos de cada usuario.

## Cobertura de la revisión documental

El 26/10/2026 se contrastaron `file_sources.py`, `sharepoint.py`, `microsoft_auth.py`,
las rutas `files`, `microsoft`, `part_setup` y `evidence`, `part_files.py` y
`source_tables.py`; en la interfaz, `PartFiles`, `PartDetailPage`, las rutas de archivos,
`viewers.ts`, `ModelViewer`, `PdfViewer`, `DrawingSearch`, `sourcePicker.ts` y el selector nativo.
Se revisó también la configuración de Compose y los límites del conversor de vistas 3D.

Las pruebas existentes incluyen [`test_sharepoint.py`](../backend/tests/api/routes/test_sharepoint.py),
[`test_file_sources.py`](../backend/tests/api/routes/test_file_sources.py),
[`test_source_tables.py`](../backend/tests/api/routes/test_source_tables.py),
[`piece-editor.test.cjs`](../frontend/tests/components/piece-editor.test.cjs),
[`native-picker.test.cjs`](../frontend/tests/components/native-picker.test.cjs) y
[`source-tables.test.cjs`](../frontend/tests/components/source-tables.test.cjs).
Se leyeron el código y las aserciones relevantes; no se ejecutaron estas suites, el selector
de Windows ni un inicio de sesión real en Microsoft en esta revisión.

## Verificación con el 3212

**Registro histórico de la fase local del 15/09/2026.** Las versiones de navegador,
migración y cifras de pruebas siguientes pertenecen a aquella comprobación, no al estado
del despliegue actual ni a una ejecución del 26/10/2026.

En la instalación local se han vinculado a las filas existentes del Bolt Eye:

| Archivo original, dentro de `1-2D y 3D Pieza` | Tamaño exacto | Etiqueta |
|---|---:|---|
| `20250523_DRW 0140S00237_07.pdf` | 1.487.728 bytes | `07` |
| `20200204_3 130 516 987_AllCATPart.stp` | 10.549.640 bytes | `2020-02-04 (nombre de origen)` |

Comprobado en Chromium **145.0.7632.6**, con la aplicación y su API reales:

- Seleccionar y vincular ambos originales desde el editor, sin subir sus contenidos.
- Ver el PDF completo, ampliar alrededor del cursor y arrastrarlo en ambos ejes. La rueda
  no desplaza la página web. Es el escaneo original: los detalles
  pequeños conservan su limitación de resolución. Sigue pendiente pedir un plano mejor.
- Cargar el STEP (**83.132 triángulos**), girar, hacer zoom y encuadrar.
- Descargar ambos mediante la interfaz: SHA-256 idéntico al original de cada archivo.
- Volver al feature y abrir de nuevo ambos visores, sin errores JavaScript de la aplicación.
- Recrear el backend y comprobar que persisten los mismos UUID, la disponibilidad y las
  lecturas por rangos. Backend/BD saludables y Alembic en `a62f58d4e930`; sin diferencias
  pendientes entre modelo y esquema en la comprobación aislada.
- Comparar tamaño, fecha de modificación y SHA-256 de los dos originales antes/después:
  permanecen intactos. El montaje de origen figura como solo lectura en Compose.
- Comprobar la instalación tras la vinculación: una ficha, dos documentos externos y cero
  archivos en el directorio de subidas. Se retiró únicamente el stack temporal de pruebas.

Se guardó un backup de BD antes de migrar. El backup, las capturas del visor y los resultados
de la comprobación están fuera del repo, en
`C:\Users\eduard.almar\.codex\scratch\inteplast-file-sources`. No contienen nuevas copias de
los originales dentro de la aplicación. El seed continúa sin dependencias de archivos personales.

**No confundir revisiones:** el PDF disponible es rev. 07; los informes de medidas citan rev. 06.
La fecha del nombre del STEP no se presenta como una revisión CAD confirmada. Ver
[definición de la pieza](../conocimiento/0-bolt-eye/3212/1-pieza-2d-3d.md).

Pruebas automáticas: **114 backend** en BD temporal (91 % de cobertura, fase de referencias),
**21 componentes** tras los ajustes de los visores, con
API simulada y red externa bloqueada, TypeScript/build, Ruff y mypy. Se prueban rechazo de
rutas, originales modificados, renombrado/revinculación con archivos sintéticos, tokens antiguos,
conflictos y conservación de borradores. No se renombra ningún original para hacer esas pruebas.
Biome pasa tras actualizar su esquema y los patrones de exclusión a la versión instalada;
`git diff --check` pasa. El build mantiene los avisos ya conocidos de tamaño de paquetes y
módulos Node opcionales de OCCT. La suite E2E general de la revisión anterior no se ha repetido;
en esta fase se ha comprobado el recorrido específico de documentos reales descrito arriba.

### Ajustes de interacción posteriores del mismo día

Se comprueba de nuevo el recorrido real en Chromium tras limpiar los textos y sustituir el
iframe por PDF.js: PDF completo, punto bajo el cursor fijo al ampliar, arrastre en ambos ejes,
encuadre y STEP con ocho arrastres verticales/diagonales seguidos, parada al soltar y reapertura.
Las tres nuevas regresiones usan un PDF vectorial sintético de dos páginas y el control 3D real;
comprueban además cambio de página, desmontaje/reapertura y dirección de giro sin bloqueo en polos.
Capturas y resultado en `viewer-interaction-verification.json` dentro de la carpeta de scratch
anterior. En esta fase no hay cambios de API ni BD. `npm audit --omit=dev` devuelve cero avisos;
el aviso moderado anterior del generador de SDK sigue fuera de las dependencias de producción.

PDF.js requiere Node 22.13+ de la rama 22 o Node 24+ para el build. El worker se empaqueta
localmente y Nginx declara el MIME JavaScript de `.mjs`. El contenido se renderiza en el
navegador, sin crear una copia de imagen en el backend. Los metadatos de origen se conservan
para vincular y descargar aunque la interfaz ya no los muestre de forma permanente.

También se comprueba el build servido desde un Nginx temporal: configuración válida, worker
con HTTP 200 y `application/javascript`, mismo recorrido de PDF/STEP y reapertura sin errores
JavaScript. Resultado en `viewer-production-verification.json`. Se retira ese contenedor al
terminar; la instalación habitual sigue usando Vite y su backend local.

### Vistas ligeras del escaneo y del molde (2026-09-15)

Los dos originales grandes están vinculados al Bolt Eye. La aplicación genera automáticamente
su GLB en el servidor y lo reutiliza al volver; la descarga entrega el original. Nueva tabla
`FilePreview`, migración `b73c69e5fa41` y endpoints `POST/GET /files/{id}/preview`.
Configuración, límites y pruebas en [vistas-3d.md](vistas-3d.md).

En aquella fase quedaban Graph, mediciones/N-numbers y marcado de zonas. Después se
incorporaron la [consulta de cotas](cotas-y-evidencia-web.md), las [portadas CAD](portadas-cad.md)
y [SharePoint](#sharepoint-microsoft-graph); el marcado libre sobre imágenes/planos sigue pendiente.
El límite de carga directa de 50 MiB sigue vigente para otros formatos 3D grandes.

### Alta de piezas desde carpetas existentes (2026-09-17; sustituida el 22/09)

El buscador de «Añadir pieza» lista las subcarpetas directas del origen común y carga todas
las páginas antes de filtrar. Elegir una registra o reutiliza su pieza, sin leer el contenido
de los documentos ni crear carpetas. Nombre y código se rellenan automáticamente y siguen
siendo editables. La carpeta se comparte entre features, pero sus adjuntos se eligen por feature.
La asociación local es temporal; no implementa todavía Microsoft Graph. Se mantiene la pregunta
[A12](preguntas-abiertas.md) sobre si esa raíz común coincide con la organización real en la nube.

### Selector nativo y alta desde Metrología (2026-09-22)

Nueva pieza y Vincular/Cambiar archivo vinculado abren los diálogos de Windows, con
`ASSETS_HOST_PATH` como ubicación inicial (`Exemples` en el `.env` existente desde el 22/10). El botón
separado de subir/reemplazar archivos de la pieza se ha retirado.

El backend Docker no puede abrir ventanas en el escritorio. El plugin Vite
`frontend/native-picker.ts`, cargado por `npm run dev`, proporciona el enlace local:
POST `/__native-picker` ejecuta `scripts/native-picker.ps1` con argumentos fijos y
variables de entorno. Comprueba conexión local, origen del navegador y sesión en la API.
Resuelve la selección contra la raíz real y rechaza rutas exteriores o la propia raíz.
Cancelar no modifica asociaciones. Devuelve solo rutas relativas; el backend vuelve a
validarlas al vincular. Los originales no se suben ni se copian.

Carpetas y archivos usan el mismo explorador moderno de Windows (`IFileDialog`), con
`FOS_PICKFOLDERS` para carpetas. `SetFolder` fuerza `ASSETS_HOST_PATH` en cada apertura,
incluido Cambiar archivo vinculado, sin reutilizar otra ubicación recordada por Windows.
El selector tiene una ventana propietaria y muestra explícitamente el diálogo:
el arranque oculto de PowerShell también podía ocultar su primera ventana de selección.
El proceso avisa cuando Windows confirma que el diálogo es visible. Si no aparece en
20 segundos, se cierra y devuelve un error recuperable; la selección tiene un límite
de cinco minutos. Se cierra con la X, Escape o Cancelar del propio explorador, sin
controles adicionales en la web. El helper devuelve `null` explícito incluso en PowerShell
5.1; cerrar no muestra errores ni modifica el vínculo o la pieza. Cerrar la conexión
termina el selector pendiente. Cambiar la selección no crea ninguna pieza.
La prueba optativa `INTEPLAST_TEST_NATIVE_DIALOG=1` de `native-picker.test.cjs` abre
ambos diálogos reales, comprueba la ruta en su interfaz y los cierra sin seleccionar.

**Alcance:** funciona en el servidor Vite de la instalación Windows local. Una web
publicada con Nginx o abierta desde otro ordenador necesita el modo
[SharePoint](#sharepoint-microsoft-graph), que usa un selector dentro de la web.

Endpoints autenticados adicionales:

- POST `/parts/discover`: propone nombre, código y archivos sin registrar la pieza;
  informa si la carpeta ya está vinculada a otra ficha.
- POST `/parts/register`: crea la identidad, archivos y features en una transacción.
  Una carpeta registrada produce conflicto, sin renombrar ni reutilizar su pieza.
- PUT `/parts/{id}`: guarda la cabecera y la lista `files` juntos. Cada archivo tiene
  tipo, nombre visible y selección de principal; los nuevos deben estar dentro de la carpeta.
- POST `/parts/{id}/read-data`: lee mediciones y prepara las correcciones compatibles,
  guardando un resumen de fuentes y resultado. GET en la misma ruta consulta su progreso
  sin iniciar otra importación. Los endpoints antiguos `/setup` y `/refresh` permanecen
  por compatibilidad, pero la interfaz ya no utiliza la modal.

La lista editable se guarda en `PartFile`; `PartReference` identifica los principales
y las ausencias explícitas. Las referencias usan también `PartDocument.kind`: `reference_part`, `reference_scan`,
`reference_mold`, `reference_drawing`. Una referencia anterior conserva su registro como
evidencia. Vincular la pieza a un feature crea asociaciones iniciales a sus archivos, sin
copiar bytes ni sobrescribir filas existentes. El plano elegido se usa en Metrología
aunque el nombre del PDF no contenga DRW o Plano.
