# Retardo de captura en SF5

**Omitir la resta de 2100 ciclos redujo el error absoluto mediano de 135 a 6 muestras frente a CRS.** Mejoraron 27 de 32 pares. Con el descuento omitido, 21 de 32 quedaron a 40 muestras o menos del inicio estimado. Se conservaron los valores extremos.

| Sintonía (kHz) | Pares | Mediana con descuento | Mediana sin descuento | Error absoluto mediano con y sin descuento | Órdenes que mejoraron |
|---|---:|---:|---:|---:|---:|
| 2165000 | 17 | −133 | +1 | 133 → 4 | 3/3 |
| 2165020 | 15 | −132 | +2 | 135 → 9 | 2/3 |
| Total | 32 | −133 | +1 | 135 → 6 | 5/6 |

Las dos sintonías cumplen los criterios del [plan previo](plan_original.json). El código descuenta el retardo por separado en MIB y en SF5. No hay dos restas consecutivas sobre el mismo valor. Si la marca de origen y la de captura comparten latencia, la diferencia de tiempos ya la cancela y el descuento adicional introduce un sesgo.

## Alcance de la evidencia

Los 12 ensayos y dos controles terminaron sin errores. Se confirmó el MIB en 7 de 12 ensayos y en ninguno de los dos controles. De 38 capturas SF5, seis quedaron excluidas por falta de anclas suficientes. Las 32 restantes proceden de seis órdenes. La edad mediana del ancla fue de 1575 ms.

La coherencia máxima de CRS fue 0,628, inferior al umbral de 0,8. Ningún par tuvo confirmación independiente por PSS/SSS y no se evaluó el CFI. La mejora relativa a CRS justifica contrastar la hipótesis con una segunda referencia. La causa física sigue abierta. El resultado no se extrapola a MIB ni a otras tasas de muestreo.

Las 14 consultas acumulativas a Monogoto devolvieron cero eventos. La línea y el APN permanecieron desconectados. El experimento fue de recepción pasiva y no intentó registrar la SoftSIM.

Se verificaron en la placa la aplicación experimental y la tabla de particiones. El GPS se conserva en la copia local indicada en [README](README.md).
