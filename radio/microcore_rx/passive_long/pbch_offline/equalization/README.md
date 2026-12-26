# Ecualizacion PBCH sintetica en PC

Ejecutar desde esta carpeta con Python y el entorno x64 de MSVC 14.44.35207
mediante `python -B bench.py`. La compilacion se hace en TEMP. Se necesitan
las fuentes locales indicadas en ../summary.json, los vectores y resultados
previos y ../reference. Se leen sin regenerarlos. El programa verifica sus
huellas y escribe cases.jsonl y report.json en esta carpeta.

## Resultado

De 1936 casos, los 1936 reproducen la referencia, cero fallos del banco.
Coinciden 464640 posiciones y 929280 muestras, sin tolerancia ni cuantizacion.
Las 7744 filas completas de exact.cpp son identicas byte por byte, incluidas
puntuaciones, multiplicidades y palabras. Las 1936 decisiones de la cola C
coinciden en todos los campos con sus originales y con la referencia exacta.

Contra la expectativa del vector coinciden 1935 de 1936. La unica discrepancia
es la ya presente en el caso 1093. PCI 364 con decoder 365, segmento inyectado
3, aceptacion en segmento 2 con SFN 962, 15 PRB, 2 puertos, PHICH 0/0, usable.
La palabra elegida en ese segmento tiene puntuacion 136 y optimo unico.
No hay diferencia previa en posiciones, muestras, puntuaciones ni decisiones
respecto al ensayo sin grilla. Esta falsa aceptacion en un control sintetico
no estima una tasa de error en radio.

## Metodo y limites

- Se insertan literalmente las lineas 253-257, 974-984 y 2356-2387 de
  dl_rar.c en la plantilla temporal. El registro de acceso llama al grid_at
  original y guarda 1000*l+k. Se comprueba la lista completa ordenada por
  simbolo, con 48, 48, 72 y 72 posiciones. demod_symbol carga bins previamente
  sintetizados para los dos lados de DC y deja centinelas en los huecos.
- Las entradas son constantes conocidas por puerto con fases 1, i, -1, -i,
  desplazadas segun el indice del vector. Los puertos inactivos tienen ganancia
  cero. El silencio usa la rama de un puerto. Se conoce el numero de puertos,
  con alternancia FSTD 0/2 y 1/3 en cuatro puertos. Se genera cada par en
  Python y se invierte la matriz compleja mediante determinantes. Los valores
  de entrada son enteros pequenos representables exactamente en float32.
- Tanto las posiciones reservadas como los desplazamientos CRS usan el PCI
  del decoder. En wrong_pci solo se perturba Gold. No se ejercitan estimacion
  CRS, FFT, adquisicion, seleccion ciega de rama, ruido ni canal variable.
  Se usa std::complex<float> en MSVC, sin inferir equivalencia con el hardware.
- Solo se reenvian casos exactos. El alfabeto textual de ambos decodificadores
  se reconstruye por igualdad exacta con -1, 0 o 1, unificando los dos ceros.
  Se comprueba byte por byte la entrada contra la congelada antes de ejecutar.
- cases.jsonl guarda por indice las huellas SHA-256 de la grilla con cabecera
  y canales (PACK), posiciones int32, muestras float32 originales, matriciales
  y resultantes en little endian sin normalizar ceros, junto con decisiones y
  primeros desvios de cada comprobacion. report.json anota las huellas de
  compilador, codigo, fragmentos y flujos completos. El estado de salida indica
  regresiones respecto al ensayo congelado. unexpected refleja por separado
  las discrepancias contra la intencion de los vectores.
- Se mantiene la procedencia de los fragmentos del receptor y de srsRAN
  (AGPL-3.0-or-later) documentada en ../summary.json y ../reference/provenance.json.
