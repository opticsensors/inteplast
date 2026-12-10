# Normalización de los informes internos · 9 de diciembre de 2026

Estado local del 09/12/2026. La [selección de informes oficiales](../docs/metrologia-informe-oficial.md) recoge los archivos de trabajo, las versiones archivadas y los seis soportes con sus muestreos probables.

En `Exemples reestructurados` se revisaron los **372 libros** situados en la ubicación de informes internos de las 21 piezas. Cambiaron **325**. En los otros **47** las reglas aplicadas no encontraron una edición deducible. La 2820 carece de informe interno. Los libros de cliente, métodos, soportes y cálculos auxiliares quedan fuera de este censo.

## Cambios realizados

| Convención | Aplicación |
|---|---|
| Cavidad | Se unificaron 6.893 cabeceras explícitas en el formato `Cav.n`, conservando el número físico. |
| Cota y lado | Se repitió la cota en 500 filas RIGHT de pares consecutivos LEFT/RIGHT. En la 3186, muestreo 01, la fila 16 de `DR_100%` conserva la cota 102 y la lectura de I16, 42,586. |
| Presión | Se normalizó la unidad en 36 rótulos simples y 40 compuestos, y se trasladó la presión explícita de la pestaña a 11 cabeceras de grupo. Se conservaron las demás condiciones escritas. |
| Presiones en columnas | En 3051/01, 3205/13 y 3206/15 cada presión se rotuló encima de su columna. Una cabecera combinada de cavidad solo se extendió cuando abarcaba el grupo. Si la fuente carecía de cavidad, se indicó «Cavidad sin identificar». |
| Grupos verticales | En 3214/03 (`param` y `Sketch2`) y 3237/16 (`DR`) se rotularon diez bloques y se repitieron sus cavidades antes de los valores. Se mantuvieron los textos originales de humedad y enfriamiento. El registro de bloques conserva las posiciones anteriores a las filas insertadas. |
| Retoques | Se añadió `HISTORY` a los cuatro libros que carecían de la hoja. En 3195/16 se copió literalmente a `Remarks` la nota del propio informe que limita la corrección a la cavidad 1. Los otros tres bloques quedan sin observación añadida. |
| Revisión de plano | Las 74 revisiones numéricas detectadas junto al rótulo explícito en 30 libros están vinculadas mediante fórmula. Se conservaron las fórmulas. |

## Resultado del lector

Se ejecutó `report_rows`, el lector de tablas del backend, sobre cada libro antes y después. Se comparó la multiplicidad de cada combinación de hoja, cota, cavidad, evaluación, unidad, nominal, tolerancias y valor dentro de su libro. Se comprobaron también por libro las posiciones de fórmulas auditadas y sus estados, ajustando la coordenada en las hojas con filas insertadas.

| Control | Antes | Después |
|---|---:|---:|
| Registros devueltos en los 372 informes | 834.367 | 834.459 |
| Celdas auditadas por el lector de fórmulas | 588.196 | 588.196 |

Se conservaron todas las observaciones anteriores según esa comparación. El lector devuelve **92 registros adicionales**: 12 en 3206/17, 32 en 3237-20/08 y 48 en 3174/26. Cuatro de los doce de 3206/17 quedan sin confirmar. Las celdas que aportan los resultados ya estaban en los originales. Las posiciones y estados auditados de las fórmulas coincidieron. En los dos XLSM modificados se verificó además el mismo código fuente en los 14 módulos VBA de cada libro. La huella del archivo cambia al guardarlo.

En la 3218, `intern.06`, el lector recupera N2207 en P50 de la cavidad 8: **2,629 / 2,622 / 2,625 / 2,624 mm** asociados a **400 / 500 / 600 / 700 bar**. El control de N40 de la 3051 conserva 12,445 en H22. La comparación se hizo en memoria a partir de los Excel. La base PostgreSQL, la GUI y los originales de `Exemples` no se actualizaron.

## Pendiente antes de dar por validadas todas las cotas

- **Lector de la web.** Verificar la lectura de cada bloque vertical y de todas las condiciones combinadas. En 3174/25, N801, el lector aún deja sin confirmar dos de los tres SET aunque la hoja ya los rotula. En 3214/13 sigue pendiente reconocer las FAI y distinguir ensayos de copias.
- **Metrología.** Identificar las filas de la 3226, las columnas de la base de la 3288, las cotas con sufijos ambiguos y los bloques históricos cuya procedencia requiere confirmación. Se mantienen los resultados cualitativos, las fórmulas, los colores y los datos heredados. Falta acordar la interpretación de los casos sin una marca explícita.
- **Edición vigente.** Se conservaron las ediciones existentes. La normalización de cabeceras no certifica cuál fue aprobada. El [estudio de versiones](seleccion-informes-metrologia-2026-12-09.md) conserva las huellas previas y las decisiones pendientes.
- **Comparación de la aplicación completa.** Tras implementar la selección de informes y la lectura de contexto, repetir la importación en una base de prueba y contrastarla con la [referencia previa de la aplicación](datos/referencia-metrologia-2026-12-09/resumen.json). Esa referencia incluye lotes ya importados de distintos orígenes y tiene un alcance diferente del recuento directo de las tablas Excel.

## Herramientas y recuperación

Las tres herramientas están en [prototypes/data-explorer/metrologia](../prototypes/data-explorer/metrologia). `normalizar_informes.py` analiza cabeceras y prepara los cambios. `normalizar_bloques.py` organiza tablas horizontales o verticales. Ambos admiten la raíz y un directorio de auditoría exterior; para escribir se añade `--aplicar`. Se trabaja sobre una copia mediante Excel con macros y actualización de enlaces desactivadas, se relee el resultado y se verifican los valores antes de sustituir cada archivo. `comparar_normalizacion.py` usa el lector del backend sin escribir en la aplicación.

La [auditoría local](datos/normalizacion-excel-2026-12-09/) queda fuera de Git. `plan.jsonl` conserva la huella inicial de cada libro; `aplicacion.jsonl`, `bloques.jsonl` y las pasadas en `complemento/` y `revisiones/` registran los cambios y reintentos. `contraste-lector.jsonl` identifica cada verificación por libro y huella. Los índices de fila y columna de los planes son de base cero. Para recuperar un original se localiza su ruta relativa bajo `originales/`, `antes-bloques/` o `complemento/originales/` y se comprueba que la huella SHA-256 coincide con la inicial de `plan.jsonl`. Las copias anteriores a pasadas intermedias pueden diferir del original.
