# Contenido de los ficheros por pieza

**Documento de trabajo para la copia reestructurada y la reunión con INTEPLAST. Actualizado el 01/12/2026.** El objetivo es que la aplicación pueda localizar una cota en el plano, leer su medición en el Excel y relacionarla con un retoque cuando haya constancia de esa relación. [Plan de carpetas](estructura-de-carpetas-por-pieza.md)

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

## 3. PowerPoint de correcciones

**Pendiente de acordar con quien prepara el plan de retoques.** Revisar una diapositiva real y el informe del muestreo que comprueba esa acción.

1. **Identificar la acción.** ¿Dónde figuran el plan, el número de acción, la pieza o componente y las cotas afectadas? Confirmar qué información se escribe como texto y cuál queda solo en una imagen o flecha.
2. **Interpretar el cambio.** ¿Cómo se expresan el ajuste, su dirección y su unidad? Si importa para ejecutarlo, aclarar si la magnitud es total o por lado. Acordar cómo distinguir una propuesta, un retoque ejecutado y un resultado medido.
3. **Identificar la comprobación.** El registro acordado está en `HISTORY` del Excel. Una mención del `intern` en la diapositiva es opcional y puede servir de evidencia para completar el histórico. [Ejemplos de retoques y muestreos](../conocimiento/retoques-por-muestreo.md)

## Cómo comprobar lo acordado

Tras la reunión, anotar aquí las convenciones confirmadas y probarlas con otra pieza. Para una de sus cotas, comparar lo que extrae la aplicación con la página del plano, la celda del Excel y, cuando haya un retoque relacionado, la diapositiva correspondiente. Si falta un dato o la relación es ambigua, registrar el caso para revisar la convención o la regla de lectura.
