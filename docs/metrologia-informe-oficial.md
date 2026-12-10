# Informes de trabajo de metrología · 9 de diciembre de 2026

Cada combinación de pieza, variante y muestreo tiene un único Excel de trabajo. Hay 355 informes numerados. En la copia reestructurada, el índice de cada carpeta de metrología permite llegar al informe activo, a sus fuentes en **Revisiones anteriores** y a los documentos sin número de muestreo en **Soportes**.

## Qué significa «sin muestreo identificable»

Se ha comparado cada serie de medidas del libro sin número con las medidas de las cavidades en los informes numerados. Se cuentan series distintas y se comparan los valores redondeados a tres decimales. El mismo conjunto de medidas puede aparecer en varios muestreos. Una coincidencia orienta sobre el origen, pero no prueba la fecha del ensayo.

| Pieza (informes activos) | Libro de soporte | Resultado |
|---|---|---|
| 3186 (22) | 3186-00.xls | Los muestreos 18, 19 y 20 empatan con 35 de 107 series. |
| 3195 (21) | 3195 (2).xlsx | El 18 es el más probable con 32 de 36 series. El 19 comparte 11. |
| 3195 (21) | 3195.xlsx | Las 13 series coinciden tanto con el 19 como con el 20. |
| 3218 (36) | 3218-00 (2).xls | Los muestreos 10 a 14 comparten 60 de 67 series cada uno. |
| 3218 (36) | 3218-00.xls | El 21 solo comparte 4 de 66 series. La atribución es débil. |
| 3218 (36) | DR_3218-00.xlsx | Los muestreos 15 a 18 comparten 63 de 65 series cada uno. |

Estas seis fuentes se conservan con sus candidatos. Las tres piezas tienen informes numerados. La pieza 2820 ya carecía de informe interno en el conjunto de partida.

## Cómo se resolvieron las versiones

Se prioriza el informe numerado sin sufijo de copia y se conservan las lecturas distintas de las versiones secundarias con su origen y su estado sin confirmar. Las coincidencias se cuentan una sola vez. La siguiente tabla registra la fuente elegida primero y lo que aporta cada copia.

| Pieza / variante / muestreo | Archivo | Papel | Lecturas conservadas | Repetidas |
|---|---|---|---:|---:|
| 3195 / 00 / 01 | 3195-00_intern.01.xls | referencia | 843 | 0 |
| 3195 / 00 / 01 | 3195-00_Int_01.xlsm | complementaria | 6843 | 0 |
| 3195 / 00 / 02 | 3195-00_intern.02.xls | referencia | 784 | 0 |
| 3195 / 00 / 02 | 3195-00_Int_02.xlsm | complementaria | 6909 | 0 |
| 3202 / 00 / 04 | 3202-00_intern.04.xls | referencia | 1754 | 0 |
| 3202 / 00 / 04 | 3202-00_intern.04_2.xls | complementaria | 0 | 1754 |
| 3205 / 00 / 14 | 3205-00_intern.14.xls | referencia | 2576 | 0 |
| 3205 / 00 / 14 | 3205-00_intern.14_1.xls | complementaria | 1745 | 1935 |
| 3205 / 00 / 14 | 3205-00_intern.14_2.xls | complementaria | 28 | 3652 |
| 3206 / 00 / 02 | 3206-00_intern.02.xls | referencia | 1320 | 0 |
| 3206 / 00 / 02 | 3206-00_intern.02_per GPF.xls | complementaria | 0 | 772 |
| 3206 / 00 / 07 | 3206-00_intern.07.xls | referencia | 1150 | 0 |
| 3206 / 00 / 07 | 3206-00_intern.07_versio FM.xls | complementaria | 858 | 622 |
| 3218 / 00 / 22 | 3218-00_intern.22.xlsx | referencia | 8622 | 0 |
| 3218 / 00 / 22 | 3218-00_intern.22.xls | complementaria | 72 | 3568 |
| 3218 / 00 / 22 | 3218-00_intern.22_old.xls | complementaria | 0 | 4384 |
| 3218 / 00 / 27 | 3218-00_intern.27.xls | referencia | 33416 | 0 |
| 3218 / 00 / 27 | 3218-00_intern.27_VdB.xlsx | complementaria | 808 | 0 |
| 3233 / 00 / 04 | 3233-00_intern.04.xls | referencia | 5695 | 0 |
| 3233 / 00 / 04 | 3233-00_intern_04.xls | complementaria | 0 | 5695 |

## Cómo lee la aplicación el Excel

La hoja INFORME identifica el libro oficial. Las hojas de medición declaran las cotas, las tolerancias, el equipo y las cavidades. El SET y la presión se conservan cuando distinguen ensayos, incluidos los bloques de presión sobre las cavidades. La pestaña HISTORY conserva el historial del libro. Las versiones anteriores del archivo completo quedan en su carpeta de archivo.

En la 3174 se conserva el SET para distinguir lecturas de una misma cota. En la 3226 se conservan 44 valores sin identificador de cota. Se pueden consultar y rastrear hasta su origen, pero atribuirlos a una cota específica exigiría nueva evidencia. Las inferencias se distinguen de los datos identificados.

El valor predeterminado de `METROLOGY_REFERENCE_ONLY` es `true`. La configuración de empresa activa expresamente este modo y la estructura de carpetas reestructurada. El lector carga el formato oficial y excluye versiones anteriores y soportes. La migración conserva rutas, huellas digitales y recuentos en el [manifiesto local](../conocimiento/datos/metrologia-oficial-2026-12-09/manifiesto.json). El [estudio de los soportes](../conocimiento/datos/metrologia-oficial-2026-12-09/soportes.json) contiene las comparaciones de origen. La comprobación de migración verifica que el nuevo formato permite recuperar los valores y estados trasladados. La validación dimensional de los valores de origen es independiente.

## Informes con varios componentes · validación local de la 3288

Se mantiene un libro oficial por variante y muestreo. Cada tabla DR sigue las columnas de la 3051. En la fila 3, junto a la hoja de origen, C3/D3 contienen «Componente» y su clave; E3/F3 pueden indicar «Plano» y la referencia de dibujo. Estas etiquetas corresponden a toda la hoja. Las cotas conservan el número original y la importación las distingue por componente y revisión. Una pieza sin estas etiquetas conserva la lectura ordinaria.

En los originales de los muestreos 01–04 de la 3288, la fila 14 de las hojas identifica BSG-296-01 (BASE) y BSG-296-02 (TAPA). La referencia BSG-296-00 de la cabecera es del conjunto. La herramienta `prototypes/data-explorer/metrologia/informes_componentes.py` recupera las tablas ausentes del archivo de versiones anteriores y conserva las tablas activas de TAPA, incluidos sus estados. Antes de sustituir cada libro comprueba los datos por hoja, celda original, número de cota, cavidad y valor. Guarda copias de los libros previos fuera de la carpeta de ingesta.

| Muestreo | Lecturas BASE | Lecturas TAPA |
|---|---:|---:|
| 01 | 5.120 | 3.478 |
| 02 | 5.023 | 3.016 |
| 03 | 5.023 | 3.083 |
| 04 | 5.023 | 3.118 |
| **Total en la web local** | **20.189** | **12.695** |

En la revisión 1.0, el buscador ofrece 138 cotas de BASE y 117 de TAPA. Los dos STEP y el plano activo de TAPA se asocian mediante el nombre del componente o la referencia del dibujo. El plano de BASE permanece en «Pendientes de confirmar». La entrada de BASE abre la página del plano, donde figura «Archivo no encontrado». Molde tiene una galería por pieza con acceso a su carpeta. Pieza real conserva sus entradas por componente.
