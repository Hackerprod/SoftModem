# Calidad de pilotos y paridad de ajuste en s8

## Observación histórica anterior a SOLOARENA

En las mismas seis series y con las mismas exclusiones que
[SOLO_HISTORY](SOLO_HISTORY.md) se incluyeron ahora todas las parejas
postcalibración con el canal temporal de promedio, hubiera o no suma.
Quedaron 984 parejas en 40 reinicios, con 935 primeras asignaciones
fiables. SCRATCH, BALANCE, BOUNDARY y CONFIRM emplearon el brazo B.
TONE usó el A de promedio. CONFIRMHOLD usó B continuo. En la fase de
barridos intercalados cada reinicio aportó 11 parejas por paridad y
en la continua aportó 24. No se incluyeron los controles de SOLO.

La paridad de ajuste se registró en cada lectura. Un valor indica qué
referencias de s8 de los puertos 2 y 3 se usaron para actualizar el
canal. Las observaciones alternas que quedan entre esos pilotos se
reservan para la medida T23. Los valores de T23 entre paridades se
calculan sobre tonos distintos.

| Fase inicial | Reinicios | Paridad | Turnos | Primera fiable | Acierto inicial | Pareja válida |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 22 | 0 | 268 | 256 | 204 | 253 |
| 0 | 22 | 1 | 268 | 256 | 184 | 255 |
| 2 | 18 | 0 | 224 | 212 | 134 | 201 |
| 2 | 18 | 1 | 224 | 211 | 146 | 203 |
| Ambas | 40 | 0 | 492 | 468 | 338 | 454 |
| Ambas | 40 | 1 | 492 | 467 | 330 | 458 |

En la fase 0, la paridad 0 ganó en aciertos iniciales en 13 reinicios,
empató en cuatro y perdió en cinco. En la fase 2 ganó en seis, empató
en tres y perdió en nueve. En la suma de los dos modos, al contar parejas recuperadas,
la paridad 0 ganó en siete sesiones, empató en 23 y perdió en diez. Los totales agrupados de la tabla incluyen todas las ausencias.

Las diferencias de la tabla siguiente son paridad 1 menos paridad 0.
En cada reinicio se restan las medianas de todas las primeras fiables
dentro de cada paridad, después se toma la mediana de las diferencias
de los reinicios. La escala es 0,0001. Menos dispersión es favorable
y más coherencia es favorable.

| Fase | ΔT01 | ΔT23 | ΔT11 | ΔD0 | ΔD1 | ΔD11 |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 60 | 115,5 | −20 | 33,25 | 17,75 | 47,75 |
| 2 | −117 | 107,5 | 9 | −46 | −67,5 | −20,25 |
| Ambas | −57,5 | 115,5 | 9 | 0 | −33,75 | −0,75 |

T23 subió en 23 de 40 reinicios con la paridad 1, D1 bajó en 23
y D11 bajó en 20. La dispersión temprana D0 precede a la actualización
de s8. También cambia en el mismo sentido que D1 al separar las fases.
La comparación mezcla evolución de la señal y selección de pilotos.

## Posición en el calendario

Con j desde cero para las parejas posteriores a la calibración se
verificó en las 984 parejas la asignación de paridad

~~~text
paridad = ((j >> 1) XOR (j >> 2) XOR (modo - 2)) AND 1
~~~

Los modos 2 y 3 corresponden a fase inicial 0 y 2. La agrupación
por posición elimina la inversión entre modos. En j módulo ocho
igual a 0, 1, 6 o 7 hubo 350 aciertos iniciales y en las otras
posiciones 318, ambos sobre 492. Al admitir la segunda oportunidad
hubo exactamente 456 parejas válidas en ambos grupos. Fase, posición
y paridad están vinculadas por diseño. Las observaciones de una
paridad no se realizaron sobre los mismos símbolos que las de la otra.

## Contraste descriptivo fijado antes del control físico de SOLOARENA

Si se abren los dos bloques principales de SOLOARENA, repetir la tabla
por fase en esas ocho sesiones independientes, manteniendo fuera los
dos controles. Comprobar para cada bloque por separado si se conserva
el sentido de los aciertos al primer intento en las dos fases y mostrar
las parejas totales, las ausencias y las diferencias de calidad aunque
el sentido no se conserve. Se conservan las sesiones con señal mala.
Una sesión técnicamente no verificable queda señalada. El diagnóstico
de paridad no cambia la selección, los umbrales ni el orden del
ensayo. Este calendario por sí solo no identifica un efecto causal.
