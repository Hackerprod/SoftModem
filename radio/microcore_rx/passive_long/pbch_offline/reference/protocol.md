# Protocolo de referencia PBCH

Antes de calcular los CRC, el programa de referencia maximiza la suma de las 480 correlaciones con signo, con cero para silencio. Recorre los 64 estados de inicio, exige cierre exacto y conserva la palabra de 40 bits de menor valor numerico entre todas las soluciones empatadas. Cuenta cada ruta optima con enteros de 64 bits. La eleccion de palabra no depende del CRC ni de los campos de MIB.

Se procesan los 1936 casos congelados en sus cuatro segmentos. Solo una vez terminada la busqueda se procesa el CRC de cada palabra elegida y se compara la primera aceptacion bruta, seguida de la politica de uso, con el ensayo original. Se conserva el rechazo de carga cero. La instrumentacion separada del caso 1093 registra exclusivamente los segmentos realmente alcanzados por la implementacion original. El segmento posterior a un retorno anticipado carece de traza original.
