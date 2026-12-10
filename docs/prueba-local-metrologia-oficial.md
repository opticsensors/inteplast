# Prueba local de lectura de metrología · 9 de diciembre de 2026

**Corrección verificada en local.** El lector conserva por separado las celdas que coinciden en valor y cavidad, con su procedencia y estado. Tras releer las cuatro piezas afectadas se recuperaron 854 observaciones en la 3218, 19 en la 3205, 5 en la 3051 y 3 en la 3056. La base local contiene ahora 1.094.701 observaciones vigentes, el mismo total que los informes oficiales. La tabla siguiente documenta la prueba anterior a la corrección.

Se actualizó la base de datos de la web local para las 21 piezas. El conjunto oficial tiene 355 libros. Las 21 consultas a la API de la ficha respondieron con HTTP 200. En 19 piezas se comprobó una cota concreta, en la 3226 hay 44 valores sin cota identificada y en la 2820 no hay informe interno. Se ajustaron las rutas antiguas de las fichas cuya carpeta había cambiado con la reestructuración, por coincidencia única de código.

Se comparó el último lote de cada revisión, muestreo y cavidad antes y después del cambio de lector. Para comparar valores se agruparon las filas por pieza, número base de muestreo, cavidad, lista de cotas y valor redondeado a ocho decimales, contando repeticiones. La comparación agrupa las variantes y condiciones del mismo número de muestreo y las revisiones. No acredita por sí sola el SET, la presión, la tolerancia o la revisión de cada fila. La columna de referencia interna excluye las rutas Customer y Customers.

| Pieza | Todas antes | Ahora | Antes fuera de carpetas de cliente | De esas, coinciden |
|---|---:|---:|---:|---:|
| 2820 | 0 | 0 | 0 | 0 |
| 3051 | 12388 | 12942 | 12388 | 12388 |
| 3056 | 24933 | 29498 | 24933 | 24805 |
| 3167 | 105770 | 49542 | 45730 | 45730 |
| 3168 | 22151 | 13608 | 9840 | 9840 |
| 3174 | 196232 | 97597 | 68859 | 68859 |
| 3186 | 29255 | 25820 | 21311 | 21311 |
| 3195 | 59039 | 23909 | 22836 | 22595 |
| 3197 | 11436 | 9568 | 11436 | 8328 |
| 3202 | 7779 | 7439 | 1467 | 1467 |
| 3205 | 44625 | 38215 | 28427 | 27627 |
| 3206 | 19869 | 16055 | 10053 | 10053 |
| 3212 | 3120 | 9605 | 3120 | 2317 |
| 3214 | 2164 | 2824 | 1404 | 1404 |
| 3218 | 542909 | 566053 | 344814 | 341311 |
| 3226 | 0 | 44 | 0 | 0 |
| 3233 | 64534 | 161490 | 20904 | 20904 |
| 3237 | 27741 | 8450 | 6881 | 6723 |
| 3238 | 18638 | 6038 | 5002 | 5002 |
| 3288 | 12695 | 12695 | 12695 | 12695 |
| 3309 | 4447 | 2428 | 1463 | 1463 |
| Total | 1209725 | 1093820 | 653563 | 644822 |

En la 3167 había 60.040 lecturas en Customer. Se recuperaron las 45.730 anteriores de los informes internos. En la 3056, 128 lecturas sin coincidencia procedían del comparativo MIN MAX del muestreo 7. En la 3195, 241 procedían del comparativo húmedo/seco del muestreo 8.

La primera lectura dejó fuera 881 observaciones. La relectura descrita al inicio recuperó las 881 y cerró la diferencia de recuento. Las diferencias respecto al lector anterior y las diferencias entre el Excel oficial y la web son dos comprobaciones distintas. La referencia anterior contiene interpretaciones del lector previo y carece de validación dimensional independiente.
