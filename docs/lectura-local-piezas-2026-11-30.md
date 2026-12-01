# Lectura local de las 21 piezas · 30 de noviembre de 2026

Se comparó la lectura automática de `Exemples` con el código de `80b7e62` y el alta automática de las mismas 21 piezas desde `Exemples reestructurados` en una base PostgreSQL nueva. Las pruebas parten de las carpetas y de los adjuntos propuestos por la aplicación. La ficha histórica de la 3288 tenía una configuración manual que queda fuera de la comparación.

| Qué se cuenta | Original | Reestructurado |
|---|---:|---:|
| Piezas con mediciones utilizables | 19 de 21 | 19 de 21 |
| Números de cota distintos, sumados por pieza | 3.871 | 3.574 |
| Pares revisión y número de cota, sumados por pieza | 5.747 | 5.136 |
| Documentos que aportan al menos una medición utilizable | 503 | 315 |
| PDF candidatos a plano en el alta automática | 63 | 9 |

**Dónde cambian las cotas.** Trece piezas conservan exactamente los mismos números de cota. Ocho pierden cobertura. De los 297 números que dejan de aparecer, 146 corresponden a la 3237 y 130 a la 3238. Al rastrearlos hasta los libros de la lectura anterior, todos procedían de informes de cliente. Los 21 restantes corresponden a 3167 (8), 3233 (5), 3168 (4), 3197 (2), 3174 (1) y 3202 (1). Queda pendiente verificar su origen uno a uno. La 2820 y la 3226 siguen sin mediciones utilizables.

**Cómo cambian las revisiones.** En la 3218 aparecen los niveles de hoja `004` y `004/19.2.2025`, además de `002`. En la 3167 la lectura anterior agrupaba todo bajo `02`. La nueva conserva `02` y deja como `sin-revision` los muestreos sin nivel verificable. Los pares de la tabla incluyen esa categoría. Se cuentan por separado las variantes identificadas de un mismo muestreo. La exactitud de cada valor requeriría contrastarlo con su hoja y celda.

**Planos.** En esta primera lectura automática había nueve piezas con un único PDF en la raíz de Diseño. Las otras doce quedaron sin plano adjunto. Posteriormente se preparó la demo de 21 piezas con una selección manual para esas doce. [Planos elegidos y motivos por pieza](planos-demo-inteplast.md)

**Comprobación de la 3214 (01/12/2026).** La carpeta `4- Metrologia/Interns/` contiene los Excel del 01 al 14. La gráfica muestra los muestreos con registros de la cota en la revisión elegida. En la revisión G, N10 figura del 01 al 04 y N44 del 03 al 09. En la revisión A, N44 figura en 10, 11, 12 y 14. El lector deja pendientes las tablas `FAI`, `FAI_EC` y `FAI-2` de `3214-00_int.13.xls` y ese libro no aporta mediciones a la ficha.

## Catálogo de features que acompaña a la prueba

La primera carga local omitió los features. Se recuperaron del PostgreSQL original de Docker los 8 features, sus 25 asociaciones con las 21 piezas, 25 notas, 66 adjuntos y 134 vínculos con cotas. Se conservaron el orden, los colores y las 24 portadas guardadas por feature y pieza. La comprobación comparó las asociaciones por código de pieza y el contenido de los 20 CAD de las portadas con sus archivos en SharePoint. Anclajes ya tenía cero piezas asociadas en el original.

Diez vínculos recuperan una definición histórica de cota y revisión que faltaba en la base nueva. Las mediciones siguen siendo las de la relectura. Se comprobaron las huellas de los 3.591 lotes de medición y los 62 adjuntos de pieza antes y después. La portada de Tetones para la 3288 se conserva con su CAD de origen. La ficha de la pieza mantiene la base y la tapa como candidatos sin un CAD principal automático.

### Catálogo definitivo de la copia reestructurada

La comparación con las nueve carpetas de primer nivel de SharePoint identificó un cambio de feature. La ficha anterior de Clips conserva su identificador en el tipo A. El tipo B tiene ficha, color e identificador propios. Las cinco notas específicas siguen el código de la pieza que citan. La advertencia general H-301 sobre medir con la pieza montada se conserva en ambos tipos.

| Feature | Piezas | Notas | Vínculos con cotas |
|---|---|---:|---:|
| Clips en pieza A | 3174, 3186, 3218 | 4 | 36 |
| Clips en pieza B | 3195, 3226, 3309 | 3 | 5 |

El catálogo queda con 9 features, 21 piezas y 25 asociaciones. Las cuatro remisiones conservan la segunda asociación de cada pieza. Al seleccionar una remisión, el alta usa la carpeta de datos de ese código y propone ambos features. Anclajes sigue pendiente de identificar una pieza.

Los features de 3202, 3233, 3237 y 3238 incorporan el plano de consulta de la pieza. En 3214 y 3226 los enlaces anteriores quedan sin archivo vigente y los PDF pendientes permanecen en SharePoint. El acceso de Moldflow de 3212 apunta a su carpeta. Los 134 vínculos con cotas y las mediciones de la relectura permanecen en la base.

La adaptación de datos se puede repetir con `psql -f scripts/align-prepared-catalog.sql` sobre una base de la copia con las rutas de pieza ya reestructuradas. La operación conserva los vínculos de portadas y adjuntos y comprueba a qué grupo pertenece cada pieza antes de repartir sus datos. [Migración del catálogo preparado](../scripts/align-prepared-catalog.sql)
