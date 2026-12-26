# STEP · Diagnóstico de los intervalos de calibración

[Antecedentes](EARLY_RESULTS.md) · [Criterios de EARLY](EARLY_PROTOCOL.md)

## Pregunta y decisión fijadas antes de medir

El segundo control de EARLY indicó la clase 2 en PH2, PH6 y PH7.
En la placa, una sola condición agrupa un paso de calendario incorrecto
y un intervalo temporal no válido. La captura anterior se detuvo en el
PC al detectar el error de cierre. El firmware sigue enviando el
diagnóstico temporal tras ese cierre. En STEP el lector guarda esas
tramas sin rehabilitar el intento rechazado.

**Pregunta primaria.** Si la clase 2 reaparece durante los ocho
primeros puntos de un reinicio, ¿falló el paso de calendario, el
intervalo observado o ambos? Se programan exactamente cuatro reinicios
diagnósticos con modos 2, 3, 2, 3 e inversiones 0, 0, 1, 1. Son 32
posiciones de calibración. Se guardan también los intentos incompletos,
sin repetirlos ni llenar huecos. No se abre una serie de eficacia.

* PH0 exige paso e intervalo iguales a cero. PH1 a PH7 exigen un paso
  de dos unidades nominales de 20 ms y un intervalo positivo. El paso
  representa el calendario. El intervalo se obtiene de las marcas del
  receptor en ciclos. Se pueden comparar sus valores con el reloj de
  240 MHz sin convertir un retardo observado en una causa.
* C1 conserva la primera clase. La clase 2 requiere que falle al menos
  uno de los dos predicados. Las clases 3 a 7 se alcanzan después
  de la prueba temporal. Un cero solo se usa si se comprueba que la
  fila se ejecutó. No se imputan las clases 1 y 9 ni filas incompletas.
  Un intervalo cero puede significar que falta un predecesor consecutivo
  o que la marca no aumentó.
* Únicamente se podrá resolver la pregunta para la nueva serie con
  32/32 filas evaluables, concordancia completa y al menos una
  reaparición. Si hay faltantes, discrepancia o ninguna recurrencia,
  la conclusión conjunta es indeterminada. Se informarán por separado
  los episodios observados. La nueva serie no reconstruye el fallo
  anterior.

## Control secundario de cobertura

Por reinicio se examinan las 16 identidades de PH8 a PH103 y las
80 oportunidades de contraste. Se separan fase, orden, paridad del
estimador y detección de prefijo. En las identidades, ambos recorridos
son de control o ambos tratados. Las dos posiciones de una celda
corresponden a tratamientos previstos opuestos, no son réplicas de
una misma intervención. Un estado cero no confirma tratamiento.
Se coteja la paridad de s8 con el calendario original y se distingue
del indicador de segunda mitad. La ausencia de asignación no mide
la ausencia de señal. No se compara eficacia ni se infiere causalidad.

## Integridad y alcance

La única imagen es EARLY con SHA-256
`b9fbfadf8eb6e34b17cd083117eb1a49e6799b8bc79135bc66af5e18ff6f0e15`.
Se comprueba en la placa antes de medir. Se reutiliza la misma orden
de recepción y el mismo calendario. No se vuelve a escribir firmware.
El registro local conserva contadores acotados y las dos rondas de
paquetes diagnósticos que ya genera la placa. No se recopilan muestras,
mensajes de abonados ni contenido de difusión.

Los cierres declaran 48 grupos C1, 16 F1 y 104 Y1, cada uno enviado dos
veces. Verificar longitud, formato, versiones, índices, sumas, copias y
vínculos. Un contador de error distinto de cero permanece como veto
del experimento original aunque el diagnóstico haya llegado íntegro.
F1 hereda los errores C1 y ambos contadores no se suman. Los datos
temporales deben enlazarse con C1. Se conservan todas las exclusiones.
Los archivos de los controles previos y sus reglas de admisión
permanecen intactos.

Astra propuso el diagnóstico y Sol B validó el alcance. Se hereda la
[procedencia del receptor](SEVEN_INTEGRITY.md). Se trabaja en recepción
pasiva, sin transmisión, autenticación ni uso del perfil de abonado.
