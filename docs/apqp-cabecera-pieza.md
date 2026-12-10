# APQP de pieza · origen de los datos de cabecera

Libro revisado en modo lectura: `P_3337_APQP - NEW (1).xlsm`, en Descargas. Su copia sin el sufijo `(1)` tiene el mismo SHA-256, `34fb9eb3e42c37e47887261934a50ff89df6f3cbc4bf2deeee533068c36c6b44`. Las coordenadas siguientes corresponden a este ejemplo. La aplicación local propone la cabecera al seleccionar la carpeta y guarda los datos cuando se confirma la ficha.

## Qué leer

El libro tiene 15 pestañas. Para la ficha bastan **Lanzamiento** (`1.1.1_Project Launch info`) y **SAP** (`1.5.1_SAP Initial Data (EU)`).

| Dato de ficha | Origen | Valor en el ejemplo |
|---|---|---|
| Código de pieza/proyecto | Lanzamiento, I1. Contrastar con la carpeta de la pieza. | 3337 |
| Nombre | Lanzamiento, F10, junto a «Part Name». SAP, D6, permite contrastarlo. | Holding Plate |
| Cliente | Lanzamiento, F11, junto a «Customer Name». F12 identifica plantas y F13 al cliente final. | Robert Bosch |
| Material | SAP, B22, junto a «Material Description Nr.1». F22 guarda el código interno del material. | Ultramid B3EG6 Black 564 (Bosch pn 5513832901) · código ITP `0PA6 0235` |
| Cavidades | Lanzamiento, B44, junto a «Number of cavities». SAP, A13, contiene una fórmula que apunta a B44. | 6 |
| Descripción funcional, si se quiere proponer | Lanzamiento, F14, junto a «Final Part functionality explanation». | To hold Nox sensor |

SAP también identifica la referencia ITP del producto en B6 (`733370000`) y la referencia de cliente en G6 (`1251328560`). Son identificadores distintos del código de pieza 3337. SAP, G5 («Material Group»), describe la categoría de proceso. El bloque de inserto tiene sus propias referencias y su propio nombre, «Bushing» en D16. Conviene mantenerlo separado de los datos de la pieza terminada.

## Criterios de lectura

- Localizar las hojas y comprobar las etiquetas antes de tomar los valores. Usar I1 para verificar la identidad del libro aunque cambie su nombre. Abrir el XLSM en modo lectura, sin ejecutar macros.
- Leer las cavidades en el dato de origen B44 y admitir un entero positivo. Tratar vacíos y marcadores como `N.A.` como datos ausentes. Conservar ceros iniciales y la descripción completa de los materiales.
- Revisar también B25 y F25, destinados al segundo material. En este ejemplo ambos contienen `N.A.`. Si otro APQP declara dos materiales y la ficha admite uno, presentar ambos para revisión.
- Proponer los valores antes de guardar. Mantener el valor existente cuando falte el dato. Mostrar las discrepancias de identidad o de catálogo y conservar hoja y celda de procedencia.

## Ubicación propuesta

Un APQP vigente directamente en la carpeta de pieza, por ejemplo `3337/P_3337_APQP.xlsm`. Al elegir la carpeta, la aplicación busca un único Excel con la palabra APQP en la raíz y lo propone como adjunto de cabecera. Si hay varias copias, avisa; las sustituidas pueden guardarse en `Revisiones anteriores/`. Se han creado 21 libros reducidos desde las cabeceras locales, con el nombre `P_<código>_APQP.xlsx`. La hoja adicional `Ficha` conserva la familia en B1 junto a la etiqueta «Familia». El lector recuperó los valores de las 21 fichas, incluidos los vacíos. Los materiales y números de cavidades estaban vacíos en las 21 fichas de partida.

## Configurar pieza

1. **Carpeta de la pieza**. Obligatoria al crear la ficha mediante este flujo. Detecta el APQP y propone los adjuntos. Las cotas se leen al guardar.
2. **Componentes**. Opcional para conjuntos. Para las propuestas automáticas, identificar el componente en los nombres de archivos CAD y en cada hoja de medición del Excel (por ejemplo `DR(BASE)` y `DR(TAPA)`). El nombre del Excel por sí solo no genera una propuesta de componente.

## Valores declarados en la copia local

Tras la copia inicial se completaron los campos vacíos por petición de Eduard. Los materiales se distribuyeron de forma reproducible por familia (o nombre si faltaba la familia). Para la estimación de cavidades se usó el mayor índice de cavidad con observaciones del lector oficial, con cuatro como valor por defecto si no había índices. Una etiqueta de cavidad no acredita el total físico. Los dos clientes que faltaban comparten la etiqueta «Cliente declarado» hasta disponer del nombre. Los valores añadidos se utilizan como declarados por indicación de Eduard. Su origen se conserva en este registro.

| Pieza | Material declarado | Cavidades declaradas | Cliente añadido |
|---|---|---:|---|
| 2820 | ABS | 4 | — |
| 3051 | ABS | 4 | — |
| 3056 | PBT-GF30 | 4 | — |
| 3167 | PBT-GF30 | 8 | — |
| 3168 | PP | 8 | — |
| 3174 | PA66-GF30 | 8 | — |
| 3186 | PA66-GF30 | 4 | — |
| 3195 | PP | 8 | — |
| 3197 | PA66-GF30 | 8 | — |
| 3202 | PA66-GF30 | 4 | — |
| 3205 | PA66-GF30 | 8 | — |
| 3206 | PA66-GF30 | 4 | — |
| 3212 | ABS | 16 | — |
| 3214 | PA66-GF30 | 12 | Cliente declarado |
| 3218 | PA66-GF30 | 8 | — |
| 3226 | PP | 4 | Cliente declarado |
| 3233 | PBT-GF30 | 32 | — |
| 3237 | PBT-GF30 | 4 | — |
| 3238 | PBT-GF30 | 4 | — |
| 3288 | PP | 20 | — |
| 3309 | PA66-GF30 | 4 | — |
