# Contenido de los ficheros por pieza

**Documento de trabajo para la copia reestructurada y la reunión con INTEPLAST. Actualizado el 02/12/2026.** El objetivo es que la aplicación pueda localizar una cota en el plano, leer su medición en el Excel y relacionarla con un retoque cuando haya constancia de esa relación. [Plan de carpetas](estructura-de-carpetas-por-pieza.md)

## 1. Planos PDF

**Criterio acordado con Eduard para proponer a INTEPLAST**

1. Entregar un PDF vigente por pieza. Se prefiere una sola hoja cuando se puedan leer bien las vistas, los detalles y las cotas.
2. Se admiten varias hojas si se complementan y pertenecen a la misma revisión vigente. Las cotas pueden estar en cualquiera de ellas y la aplicación debe leerlas todas.
3. Si una corrección cambia una hoja, la hoja corregida sustituye a la anterior dentro del PDF vigente. La versión anterior se guarda como archivo separado en el histórico. Así, cada vista aparece en su estado vigente.

**Para comentar en la reunión.** ¿Cómo identificáis dentro del plano su número, su revisión y las cotas que cita el Excel? Si un dibujo sirve para varias variantes, ¿cómo indicáis qué cotas corresponden a cada referencia? En el plano compartido de la 3186, la tabla de la quinta hoja atribuye a esa variante tanto N101 (hoja 1) como N1200 (hoja 3). [Caso de la 3186](preguntas-abiertas.md#formato-plano-vigente)

## 2. Excel de metrología

**Retoques, decisión de Eduard del 01/12/2026.** El Excel del muestreo que comprueba el retoque registra el plan o la acción en su propio bloque de `HISTORY`, columna F (`Remarks`). El PowerPoint describe la intervención. [Regla y libros a los que falta la hoja](estructura-de-carpetas-por-pieza.md#retoques-del-molde)

### Cambios propuestos para extraer las cotas

**Revisión del 01/12/2026.** La gráfica usa una línea por cavidad para la cota, revisión y evaluación elegidas. Cada valor conserva su muestreo y su celda. La media entre cavidades y una columna obligatoria de unidades quedan fuera de la propuesta. El lector ya aplica mm a dimensiones lineales y admite unidades declaradas y tipos de evaluación como ángulo y rugosidad. [Gráfica](../frontend/src/components/Parts/Measurements.tsx) · [Lector](../backend/app/ingestion/measurement_tables.py)

**Alcance comprobado.** En las 21 piezas de `Exemples reestructurados` hay 372 libros en las carpetas de informes internos (incluidas las tres piezas con los informes directamente en Metrología). Se revisaron las primeras 40 filas de sus 2.334 hojas con contenido. Ninguna tenía una celda con el texto independiente `MEDICIONES`. De las 1.346 hojas con cabecera `Nominal` o `Target`, solo 70 tenían un rótulo de unidad en la misma fila o en una contigua (3167 y 3195). El recuento incluye hojas auxiliares. La carga de referencia obtuvo alguna medición utilizable en 19 de las 21 piezas. [Lectura de las 21 piezas](lectura-local-piezas-2026-11-30.md)

| Caso comprobado en el Excel | Resultado y acción propuesta |
|---|---|
| 3051, `intern.06`, `DR(100%)!H22:K22` | El lector extrae N40, diámetro, y cuatro valores con su cavidad. Este caso sirve de control al cambiar la heurística. |
| 3214, `int.13`, `FAI-2!A12:K15` | El Excel ya identifica `Nr`, nominal, tolerancias y CAV.9 a CAV.12. La app clasifica las tres hojas FAI como tablas dimensionales pendientes. Añadir `MEDICIONES` en A11 en memoria produjo exactamente el mismo resultado (cero registros). Mejorar la detección de tablas a partir de sus cabeceras, conservando el ensayo y el origen. Para N44 las cuatro cifras de `FAI!H47:K47`, `FAI_EC!H47:K47` y `FAI-2!H15:K15` coinciden. Determinar qué bloques corresponden a ensayos distintos antes de incorporarlos. |
| 3174, `intern.25`, `DR_100%`, N801 | La fila 12 ya rotula `SET 3`, `SET 4` y `SET 6`. El lector actual extrae `M215` como medida y deja `U215` y `AC215` sin confirmar por falta de contexto reconocido. Una prueba local que leyó el SET del grupo distinguió las tres lecturas de CAV.5 con sus cifras y celdas originales. Pendiente de incorporar y probar como regla general del lector. |
| 3226, `intern.01`, `DR!A13:I14` | D14 contiene 21,4 e I14 contiene 21,15. Faltan la cota del plano en A14 y el significado de la columna I. Aquí sí hace falta que Metrología identifique la cota y la cavidad, o indique si esta última no aplica. |
| 3288, `intern.01`, `DR(base)!H13:AA13` | La base rotula las columnas del 1 al 20. La tapa sí usa `Cav.1` a `Cav.20`. Las hojas ya identifican el componente. Si se desconoce qué numeran las columnas de la base, aclarar en esa cabecera si numeran cavidades o muestras. Conservar cada medición con su componente. |

**Criterio para modificar un Excel.** Cuando el dato ya está escrito, aprovechar su cabecera o etiqueta y comprobar el resultado frente a la celda original. Pedir una aclaración puntual en el informe cuando falte la identidad de la cota, cavidad, ensayo u origen. Un número repetido en hojas distintas, por sí solo, deja abierta la procedencia. [Casos por pieza](estructura-de-carpetas-por-pieza.md#revisión-de-los-excel-de-cada-pieza) · [Valores que comparten cota, muestreo y cavidad](../conocimiento/valores-por-punto.md)

### Presión de proceso en el Excel y en Cotas · 02/12/2026

**Convención para proponer a Metrología.** Cuando la presión caracterice el ensayo, escribir el valor y la unidad (por ejemplo, `400 bar`) **en la fila inmediatamente superior a los rótulos de cavidad, sobre la primera cavidad de ese ensayo**. El rótulo abarca solo las columnas de su grupo. Si toda la hoja corresponde a una presión, basta una cabecera. Si hay varias, rotular cada grupo y repetir debajo las cavidades correspondientes. Para grupos dispuestos uno debajo de otro, repetir ambas filas de cabecera al comenzar cada tabla. Si también cambian temperatura, tiempo, humedad o fase de producción, conservarlos en el mismo grupo. Para un perfil por etapas, escribir la secuencia completa, con sus unidades y tiempos cuando consten.

La carpeta y la pestaña pueden repetir la condición como ayuda para localizarla. El Excel debe permitir atribuir una presión a sus lecturas aunque se mueva o cambie de nombre. Los CSV auxiliares mantienen su convención de trazabilidad. Cuando la presión del ensayo no conste, dejarla sin identificar. Una observación en `HISTORY` o un texto como «estándar» solo se puede trasladar a mediciones concretas si está confirmado a cuáles se refiere. La presión usada para fabricar las muestras y la de una prueba de estanqueidad son magnitudes distintas. [Ejemplo del CSV de la 3197](reunion-inteplast-2026-11-20.md)

**Alcance de la comprobación.** En la copia reestructurada se examinaron nombres de pestaña y celdas de las 2.334 hojas con contenido de los 372 libros de referencia, además de rutas de Metrología y libros auxiliares. Se contrastaron valores con unidad, abreviaturas, grupos, perfiles y su contexto para descartar números de pieza, lotes y pruebas de producto. Hay evidencia de presión de proceso en los informes de **14 de las 21 piezas**. En 3212, 3226, 3233, 3238, 3288 y 3309 no se identificó una presión de proceso vinculable a las cotas en los libros revisados. La 2820 carece de informe interno. El resultado describe lo documentado en esta entrega.

| Pieza | Ejemplo localizable en el informe interno | Aplicación de la convención |
|---|---|---|
| 3051 | `intern.01`, `DR(PARAM.)!H13:J13` contiene 800, 900 y 1000 B. En `DR(4CAV_CMM)!H12` ya aparece 900 bars. | Situar los bar encima de las columnas de resultados. Identificar la cavidad si se conoce. |
| 3056 | `intern.1_100%`, `DR (PARAM.)!H12,J12,L12` | Los grupos ya indican 700, 800 y 900 bar. |
| 3167 | `Int_01`, `DR_CC(P1)` a `DR_CC(P4)`, H12 | P2 y P3 tienen 900 bar. P3 añade 100 TN. Conservar ambos ensayos. |
| 3168 | Variante 00, `intern.02`, `DR 700b`, `DR 800b` y `DR 900b`, H12 | Las tres pestañas ya repiten su presión dentro de la hoja. |
| 3174 | `intern.01`, `DR_CMM 600 BAR!I12` vacía. En `intern.02`, I12 de las hojas CMM ya recoge 600, 700 u 800 BARS. | El segundo informe muestra dónde escribir el dato que en el primero solo identifica la pestaña para ese bloque. |
| 3186 | `intern.19`, `315895!A16:A18`, 400, 500 y 600 bar. En `intern.22` hay una pestaña `DR_CMM +ball 550b`. | Llevar la condición de cada fila o pestaña a la cabecera de su grupo. Conservar SET, disparo y cavidad identificados. |
| 3195 | `intern.01`, `DR_param!I12:S12`, grupos de 700, 800 y 900 bar a 90 o 100 °C | Mantener temperatura y presión juntas para cada grupo. |
| 3197 | `intern.02`, `DR_PAR!I12:S12`, seis grupos de 135/140/145 °C a 500/600 bar. En soporte, `135ºC/500bar/3197 C1.csv` | El Excel ya identifica las seis combinaciones. Las carpetas del CSV por sí solas no bastan como registro del ensayo. |
| 3202 | `intern.04`, `3 postpreasures!K12,M12,O12`, 900, 1000 y 1100 bar | Conservar el rótulo de cada par de cavidades. El grupo contiguo «VdB Parts» queda con presión sin identificar. |
| 3205 | `intern.13`, `3 postpreasures!I13:K13`, 750, 850 y 950 bar bajo CAV.1. En `intern.18`, `DR param!I12,L12,O12` | El segundo formato ya coloca presión sobre cavidades. Conservar también inicio y fin de producción si constan. |
| 3206 | `intern.01`, `DR_Parametres!I12:U12`, perfiles P1–P4, por ejemplo 1400–900 bar. En `intern.17`, I12 de las hojas CMM a 750/850/950 bar. | Distinguir una presión fija de un perfil con varios valores. Mantener el perfil y las demás condiciones completos. |
| 3214 | `int.03`, `param!D14,D19,D24`, 600, 700 y 800 bar con 6 s de enfriamiento | Rotular cada bloque vertical y repetir la cabecera de cavidades a continuación. |
| 3218 | `intern.06`, `DR_400b` a `DR_700b`, I12 y P50. En `intern.33`, `3rd test 21-5-2026 deformation!I53`, perfil y tiempos de pospresión | En el 06, la presión ya está en la tabla. En los perfiles, conservar la secuencia. |
| 3237 | `intern.16`, `DR!D14,D19,D24,D29`, bloques de 400/450 bar con distintas condiciones de humedad | Rotular cada bloque vertical sin perder la humedad ni el enfriamiento. |

**Requisito de interfaz.** En **Cotas**, tras elegir pieza, revisión y cota, el selector **Presión de proceso** debe ofrecer las condiciones documentadas para esa selección. Al elegir una, la gráfica muestra las lecturas de esa presión por cavidad y muestreo. Los ensayos con igual presión pero distinta temperatura, perfil o condición siguen identificados por separado. Los registros sin presión se consultan como «Sin presión indicada» cuando coexisten con valores conocidos. Si para una cota no consta ninguna presión, se mantiene la consulta habitual. Prueba de aceptación: pieza 3218, `intern.06`, cota 2207, cavidad 8. P50 debe dar 2,629 / 2,622 / 2,625 / 2,624 mm al seleccionar 400 / 500 / 600 / 700 bar, respectivamente. Estado al revisar la presentación: la interfaz ofrece elemento, altura y evaluación; el selector específico de presión está pendiente.

## 3. PowerPoint de correcciones

**Pendiente de acordar con quien prepara el plan de retoques.** Revisar una diapositiva real y el informe del muestreo que comprueba esa acción.

1. **Identificar la acción.** ¿Dónde figuran el plan, el número de acción, la pieza o componente y las cotas afectadas? Confirmar qué información se escribe como texto y cuál queda solo en una imagen o flecha.
2. **Interpretar el cambio.** ¿Cómo se expresan el ajuste, su dirección y su unidad? Si importa para ejecutarlo, aclarar si la magnitud es total o por lado. Acordar cómo distinguir una propuesta, un retoque ejecutado y un resultado medido.
3. **Identificar la comprobación.** El registro acordado está en `HISTORY` del Excel. Una mención del `intern` en la diapositiva es opcional y puede servir de evidencia para completar el histórico. [Ejemplos de retoques y muestreos](../conocimiento/retoques-por-muestreo.md)

## Cómo comprobar lo acordado

Tras la reunión, anotar aquí las convenciones confirmadas y probarlas con otra pieza. Para una de sus cotas, comparar lo que extrae la aplicación con la página del plano, la celda del Excel y, cuando haya un retoque relacionado, la diapositiva correspondiente. Si falta un dato o la relación es ambigua, registrar el caso para revisar la convención o la regla de lectura.
