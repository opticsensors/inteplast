# Selección de informes de metrología · 9 de diciembre de 2026

Estado local del 09/12/2026. La [selección de informes oficiales](../docs/metrologia-informe-oficial.md) recoge los archivos de trabajo, las versiones archivadas y los seis soportes con sus muestreos probables.

## Decisión para implementar

Cada pieza conserva un informe interno vigente por variante y muestreo. Dos tandas de medición siguen siendo dos muestreos, incluso si se midieron las mismas cotas. Si hay varios ensayos dentro de una tanda, se conservan todos con sus condiciones y procedencia. Una edición sustituida del mismo informe se guarda en `4- Metrologia/Revisiones anteriores/`, al mismo nivel que `Interns/`. Si la pieza carece de `Interns/`, el informe vigente queda directamente en Metrología. Las entregas a cliente y los soportes conservan su ubicación propia. La aprobación de una edición corresponde a INTEPLAST.

## Resultado de la revisión

En las 21 piezas de la copia reestructurada hay 372 libros candidatos. De ellos, 366 llevan número de muestreo en el nombre. Nueve grupos de variante y muestreo contienen varios libros. Las cuatro comparativas separadas en la reorganización anterior ya no figuran entre estos grupos. Los seis libros sin número en el nombre quedan pendientes de comprobar por ruta o documentación antes de asignarlos.

| Pieza y muestreo | Evidencia y decisión |
|---|---|
| 3202 · 04 y 3233 · 04 | En cada pareja coinciden las celdas con valor por hoja y coordenada. Se puede evitar contar dos veces el mismo resultado. Difieren las huellas de los archivos. Conservar ambos orígenes y comprobar fórmulas, estados y metadatos de lectura antes de deduplicar automáticamente. |
| 3206 · 02 | El libro sin sufijo conserva todas las celdas con valor de la copia `per GPF` y otras 1.613. Es candidato para reproducir los valores. Esa inclusión por sí sola no certifica aprobación ni autoriza a descartar una medición independiente. |
| 3195 · 01 y 02 | Los XLS incluyen HISTORY y los XLSM organizan lecturas por cavidad. Confirmar si los segundos son soporte del informe o aportan ensayos adicionales. |
| 3205 · 14 | El libro base y los dos numerados difieren. Hay cambios en DR y en hojas de cliente. Confirmar la edición de referencia. |
| 3206 · 07 | La versión FM cambia datos en DR_PARAM(1) y tiene otras hojas. Confirmar qué ensayos o revisiones se conservan. |
| 3218 · 22 y 27 | En el 22, la versión XLSX incluye ensayos a 168 h y cambian celdas compartidas. En el 27 los libros PPAP y VdB contienen tablas diferentes. Confirmar qué se sustituye y qué se conserva como ensayo independiente. |

## Siguiente paso en la aplicación

1. Aplicar la regla a cualquier pieza, usando ubicación, variante y muestreo. Mantener la lectura actual cuando hay un único candidato identificado. Excluir el archivo de revisiones anteriores tanto con `Interns/` como sin él.
2. Detectar conflictos antes de combinar las lecturas. Conservar los candidatos con su origen y registrar la incidencia en el servidor. Cuando no se pueda determinar el vigente, mantenerla pendiente hasta que el usuario indique la referencia o se organice la carpeta. La fecha, la extensión y los sufijos no acreditan aprobación. El estudio no autoriza a mover originales.
3. Probar un informe único, dos variantes con igual número, dos muestreos sucesivos, dos ensayos reales, una copia archivada, un libro sin muestreo identificable y los nueve grupos de esta revisión. Verificar que repetir la importación conserva los mismos resultados y que al archivar una copia desaparecen sus duplicados de la consulta sin perder la trazabilidad.
4. Comparar por pieza, variante, muestreo, ensayo, cota, cavidad y celda con la [lectura anterior sin validar](datos/referencia-metrologia-2026-12-09/resumen.json). Justificar las altas, bajas y discrepancias. Las seis decisiones de contenido pendientes pueden quedar abiertas mientras se implementa y prueba la detección.

## Método y evidencia

Censo de XLS, XLSX y XLSM en la ubicación de informes internos de la copia reestructurada. Agrupación por pieza, variante y número de muestreo del nombre. Para cada pareja se compararon todas las celdas no vacías por nombre exacto de hoja y coordenada, incluidos textos y valores numéricos guardados. Los recuentos comprenden cabeceras, notas y resultados. Son diferencias de celdas, no un recuento de mediciones diferentes. La comparación no evalúa fórmulas ni acredita equivalencia de fórmulas, formato, dibujos, macros o aprobación documental. Los archivos con número distinto no se compararon entre sí.


| Muestreo | Libro A | Libro B | Solo en A | Solo en B | Valor distinto en ambas |
|---|---|---|---:|---:|---:|
| 3195-00 · 01 | `3195-00_Int_01.xlsm` | `3195-00_intern.01.xls` | 63452 | 1817 | 0 |
| 3195-00 · 02 | `3195-00_Int_02.xlsm` | `3195-00_intern.02.xls` | 63335 | 1654 | 0 |
| 3202-00 · 04 | `3202-00_intern.04.xls` | `3202-00_intern.04_2.xls` | 0 | 0 | 0 |
| 3205-00 · 14 | `3205-00_intern.14.xls` | `3205-00_intern.14_1.xls` | 173 | 2530 | 838 |
| 3205-00 · 14 | `3205-00_intern.14.xls` | `3205-00_intern.14_2.xls` | 173 | 2530 | 838 |
| 3205-00 · 14 | `3205-00_intern.14_1.xls` | `3205-00_intern.14_2.xls` | 1 | 1 | 31 |
| 3206-00 · 02 | `3206-00_intern.02.xls` | `3206-00_intern.02_per GPF.xls` | 1613 | 0 | 0 |
| 3206-00 · 07 | `3206-00_intern.07.xls` | `3206-00_intern.07_versio FM.xls` | 798 | 3999 | 176 |
| 3218-00 · 22 | `3218-00_intern.22.xls` | `3218-00_intern.22.xlsx` | 3 | 9663 | 85 |
| 3218-00 · 22 | `3218-00_intern.22.xls` | `3218-00_intern.22_old.xls` | 3 | 1542 | 69 |
| 3218-00 · 22 | `3218-00_intern.22.xlsx` | `3218-00_intern.22_old.xls` | 8121 | 0 | 22 |
| 3218-00 · 27 | `3218-00_intern.27.xls` | `3218-00_intern.27_VdB.xlsx` | 72234 | 1748 | 10 |
| 3233-00 · 04 | `3233-00_intern_04.xls` | `3233-00_intern.04.xls` | 0 | 0 | 0 |

### Libros comparados

Rutas relativas a `Exemples reestructurados` y huellas SHA-256 del archivo completo.

| Archivo | SHA-256 |
|---|---|
| `Clips en pieza B/3195/4- Metrologia/Interns/3195-00_Int_01.xlsm` | `01e07af21ff9426e70be63202454f61586c6a089f9829da165745f720ba97ba5` |
| `Clips en pieza B/3195/4- Metrologia/Interns/3195-00_intern.01.xls` | `bba881e7149f65211d454beb371e86c8ae3581bc967371d71e02c9896e4f017d` |
| `Clips en pieza B/3195/4- Metrologia/Interns/3195-00_Int_02.xlsm` | `33f7525d06622cb95c334b3a45077309cc5cbdbde884801e5c3913524a03127d` |
| `Clips en pieza B/3195/4- Metrologia/Interns/3195-00_intern.02.xls` | `5b35bd6b27b0b82fdb80495e95f9a992f42d8c9b6513d24fda427039986baf0d` |
| `6- Pockets/3202/4- Metrologia/Interns/3202-00_intern.04.xls` | `7585734c269dc069b51307b45b754964f8502604ad9528fd77b2e4106af4f1a6` |
| `6- Pockets/3202/4- Metrologia/Interns/3202-00_intern.04_2.xls` | `ea58a5d50506dde6423544dd81fcc7e0191a7a0517f9bae813662012071d49b9` |
| `2- Nervios de Soldadura/3205/4- Metrologia/Interns/3205-00_intern.14.xls` | `08e3f4d957cb632167ca5a951c7b7505807294f352bcf003e69f53b3afb63b97` |
| `2- Nervios de Soldadura/3205/4- Metrologia/Interns/3205-00_intern.14_1.xls` | `be7f23c80d750e6050333bf3226d77c9506263ec8cd243b08089490dd33b9ac6` |
| `2- Nervios de Soldadura/3205/4- Metrologia/Interns/3205-00_intern.14_2.xls` | `73d92f60a26da28fc21fe6e4ab1cf96965f99f0c0c98507221b1f9502e5b5f7b` |
| `2- Nervios de Soldadura/3206/4- Metrologia/Interns/3206-00_intern.02.xls` | `d292bb8bd4d7d97c1998bf307b046db83ee85c065ac75b76f57b7a2830d61f9f` |
| `2- Nervios de Soldadura/3206/4- Metrologia/Interns/3206-00_intern.02_per GPF.xls` | `f522af0bcceeb2cd1a04f92b9fdc4ab3442e5ce46544a0d637c8d9901c06843b` |
| `2- Nervios de Soldadura/3206/4- Metrologia/Interns/3206-00_intern.07.xls` | `3f163bdbc6b569824b7be1d6584df8e7393db3599d392ad134e6c546a823e728` |
| `2- Nervios de Soldadura/3206/4- Metrologia/Interns/3206-00_intern.07_versio FM.xls` | `2aa583f8c58642da52ee902a3a67013cf7895ff58eef24733f9440bc200dc370` |
| `Clips en pieza A/3218/4- Metrologia/Interns/3218-00_intern.22.xls` | `694baceed4a557042316b48c6149f740edd088eb482bdbda52235a9e2bb88f8d` |
| `Clips en pieza A/3218/4- Metrologia/Interns/3218-00_intern.22.xlsx` | `45cb551c200807ebf22745a6acda32b7d8e91a63ad48f05ea7a7cbcd2faf0c03` |
| `Clips en pieza A/3218/4- Metrologia/Interns/3218-00_intern.22_old.xls` | `2a061840860abd7a3c6ccb195e10bb64cabbc74ec15cdef856d4acf24d5b72b5` |
| `Clips en pieza A/3218/4- Metrologia/Interns/3218-00_intern.27.xls` | `97c1d798cceb40afdcb5762942dd348b69f4955007bfe3d45942e884f2153516` |
| `Clips en pieza A/3218/4- Metrologia/Interns/3218-00_intern.27_VdB.xlsx` | `ef1e270852a14f1bfb7c6573fc5ae52f27310ab226034efab457d95ae25c7bf9` |
| `3- Paredes muy Delgadas/3233/4- Metrologia/Interns/315595 - Test tracció/3233-00_intern_04.xls` | `a122e8b4cd95124d0c01b29decb1ebaebe1697a930f2cb4330afc0c15b2bab3b` |
| `3- Paredes muy Delgadas/3233/4- Metrologia/Interns/3233-00_intern.04.xls` | `2e8820199e225ba237dc8364d657c7c7801517f9b08ffbb6e04bec9a89d192a8` |

### Seis libros sin número de muestreo en el nombre

- `Clips en pieza A/3186/4- Metrologia/Interns/3186-00.xls`
- `Clips en pieza A/3218/4- Metrologia/Interns/3218-00 (2).xls`
- `Clips en pieza A/3218/4- Metrologia/Interns/3218-00.xls`
- `Clips en pieza A/3218/4- Metrologia/Interns/DR_3218-00.xlsx`
- `Clips en pieza B/3195/4- Metrologia/Interns/3195 (2).xlsx`
- `Clips en pieza B/3195/4- Metrologia/Interns/3195.xlsx`
