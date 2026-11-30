# Contenido de los ficheros por pieza

**Documento de trabajo para la reunión con INTEPLAST · 30/11/2026.** El objetivo es que la aplicación pueda localizar una cota en el plano, leer su medición en el Excel y relacionarla con un retoque cuando haya constancia de esa relación. La copia `Exemples reestructurados` ya está preparada y Eduard tiene pendiente revisarla a fondo. [Plan de carpetas](estructura-de-carpetas-por-pieza.md)

## 1. Planos PDF

**Criterio acordado con Eduard para proponer a INTEPLAST**

1. Entregar un PDF vigente por pieza. Se prefiere una sola hoja cuando se puedan leer bien las vistas, los detalles y las cotas.
2. Se admiten varias hojas si se complementan y pertenecen a la misma revisión vigente. Las cotas pueden estar en cualquiera de ellas y la aplicación debe leerlas todas.
3. Si una corrección cambia una hoja, la hoja corregida sustituye a la anterior dentro del PDF vigente. La versión anterior se guarda como archivo separado en el histórico. Así, cada vista aparece en su estado vigente.

**Para comentar en la reunión.** ¿Cómo identificáis dentro del plano su número, su revisión y las cotas que cita el Excel? Si un dibujo sirve para varias variantes, ¿cómo indicáis qué cotas corresponden a cada referencia? En el plano compartido de la 3186, la tabla de la quinta hoja atribuye a esa variante tanto N101 (hoja 1) como N1200 (hoja 3). [Caso de la 3186](preguntas-abiertas.md#formato-plano-vigente)

## 2. Excel de metrología

**Pendiente de acordar con Metrología.** Revisar un informe interno cumplimentado junto con el plano de la misma revisión y anotar dónde se lee cada dato.

1. **Identificar el informe.** ¿En qué hoja y cabecera figuran la pieza, la variante o componente cuando corresponda, el número y la revisión del plano y el muestreo (`intern`)?
2. **Leer una medición.** Seguir una cota desde el número del plano hasta su fila en el Excel. Identificar nominal, tolerancias, unidad, cavidad, muestra y valor medido. Aclarar cómo se reconoce una medición nueva cuando el libro contiene también valores copiados, cálculos o previsiones.
3. **Vincular el muestreo al retoque.** ¿Sabe Metrología qué plan o acción comprueba al rellenar el informe? Si lo sabe, la propuesta es anotarlo una vez en `HISTORY`, columna `Remarks`, por ejemplo «Verifica plan 10» o «Verifica acción 10.1». [Pregunta sobre la trazabilidad del retoque](preguntas-abiertas.md#a20-planes-correccion)

## 3. PowerPoint de correcciones

**Pendiente de acordar con quien prepara el plan de retoques.** Revisar una diapositiva real y el informe del muestreo que comprueba esa acción.

1. **Identificar la acción.** ¿Dónde figuran el plan, el número de acción, la pieza o componente y las cotas afectadas? Confirmar qué información se escribe como texto y cuál queda solo en una imagen o flecha.
2. **Interpretar el cambio.** ¿Cómo se expresan el ajuste, su dirección y su unidad? Si importa para ejecutarlo, aclarar si la magnitud es total o por lado. Acordar cómo distinguir una propuesta, un retoque ejecutado y un resultado medido.
3. **Identificar la comprobación.** Si solo quien gestiona el PowerPoint conoce el `intern` que verificó la acción, proponer que lo anote allí. Si el vínculo ya queda registrado en `HISTORY`, repetirlo en el PowerPoint es opcional. [Ejemplos de retoques y muestreos](../conocimiento/retoques-por-muestreo.md)

## Cómo comprobar lo acordado

Tras la reunión, anotar aquí las convenciones confirmadas y probarlas con otra pieza. Para una de sus cotas, comparar lo que extrae la aplicación con la página del plano, la celda del Excel y, cuando haya un retoque relacionado, la diapositiva correspondiente. Si falta un dato o la relación es ambigua, registrar el caso para revisar la convención o la regla de lectura.
