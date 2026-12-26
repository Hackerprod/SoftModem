# FOCAL · Contrato del instrumento tras PASS de Sol B

Se genera desde make_coast.py sin modificar los archivos existentes.
Imagen focal.bin. Nuevos focalcheck.json, focal_a.json y focal_b.json.
Se mantienen todos los calendarios y condiciones de TIDE, sus dos
controles sin reposición y su diagnóstico de transporte. El histórico
incluye el veto TIDE B1 y los barridos previos, 95 y 45.

## Captura estrictamente pasiva de la decisión

Solo PH8..103, durante la llamada primaria a esp_sdr_si_from_capture
para SI pública SF5 de cada ruta en coast_pair_fw.inc. Una sola llamada
a pcfich_from_symbol con la rama cfi inicial cero por ruta. Guardar en
la misma ejecución de pcfich_from_grid el argmáx original con > estricto,
el mérito firmado original y el margen de las dos mayores correlaciones
dividido por el mismo denominador del mérito. Comparar las dos mayores
sin redondear para el bit de empate. Ningún valor vuelve al receptor.
Excluir sondeos, PH0..7, máscaras, esp_sdr_cfi4 y demás operaciones.
Faltantes, repetición, ejecución errónea, estado inválido, valor
no finito o fuera de rango son veto. Energía cero sigue las reglas
originales, todas las correlaciones cero dan CFI 1 con empate.

Reservar 960 bytes estáticos para los registros compactos 96 por 2 por 5
sin punteros a la arena prestada. Se permiten variables transitorias
de control y enlace. Limpiar los campos entre barridos y al terminar.
Validar alineación y memoria. C1 e Y1 conservan sus contratos íntegros.

## F1

Insertar exactamente después de C1END y antes del primer Y1, primero
16 paquetes de ronda 0 y después los 16 de ronda 1. Una pausa
PACED_TICKS tras cada paquete y el cierre como C1. Cada línea
es F1, espacio y 96 caracteres base64 canónicos, 72 bytes little
endian. Terminar con F1END count=16 err=0. Un error veta el reinicio,
sin reintentos ni sustituciones. La clave JSON focal tiene exactamente
packets, count y err como coast. No guardar otra información del puerto.

| Bytes | Datos |
|---|---|
| 0..3 | Versión 4 o 132 según ronda, grupo g de 0 a 15, modo, inversión |
| 4..7 | CRC32 concatenando solo los 68 bytes de cuerpo de cada paquete C1 de esa ronda con índices 3g, 3g+1, 3g+2 en ese orden, semilla cero |
| 8..67 | 12 medidas de cinco bytes, PH8+6g hasta PH13+6g, A y B lógicos por posición independientemente del orden físico |
| 68..71 | CRC32 de los bytes 0..67 como en C1 |

Cada medida de formato <BhH lleva un byte de estado, int16 mérito y
uint16 margen, los dos en unidades de 1/10000 con redondeo al entero
más cercano y mitades alejadas de cero. Bits 0 y 1 del estado son
el CFI 1 a 3, bit 2 empate exacto, bit 3 medición correcta obligatorio,
bits 4 a 7 cero. Mérito entre −10000 y 10000, margen de 0 a 20000.
Empate exige margen cero. Margen cuantizado cero no exige empate.
Exigir dos copias idénticas de las medidas, orden, modo, inversión,
enlaces y cierres exactos. Cuando A y B tienen igual inicio exigir las
mismas medidas. Si hay asignación el CFI medido debe ser el aceptado.
Cuando falta, conservar el intento incluso si discrepa de la máscara.
Se mantienen los vetos técnicos de COAST y TIDE sin excepciones.

## Interfaz del PC

focal_scope.py ofrece los nombres de tide_scope.py, ahora con FOCAL.
focal_wire.unpack(row) valida ambas rondas y devuelve 96 parejas
(a,b) en el mismo orden que coast_wire.unpack(row). Cada medida tiene
cfi, tie, merit y margin como enteros originales excepto tie booleano.
focal_host.py acepta el mismo CLI que tide_host.py. El informe
focal_metrics.py acepta --self-test o el archivo JSON como TIDE.
Estado 0 solo si todos los reinicios requeridos para el archivo están
admitidos y 2 ante veto. Nunca mezclar controles y serie principal.

Con el desempate original por orden y comparación estricta, el
ganador 3 es incompatible con un empate exacto en el primer lugar.
Se rechaza también esa combinación. En el enlace de cada ronda se
usan los cuerpos C1 originales de esa misma ronda.
