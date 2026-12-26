# Calidad de SSS en ESP32-S3

[Plan](plan.json) · [Datos UART y consultas de Monogoto](ensayos.json) · [Resumen](resumen.txt) · [Binario](bin/cell_scan.bin)

Cada orden alterna cuatro vueltas de doce fases. Las cuatro primeras órdenes son de exploración, las dos siguientes controles desplazados y las dos últimas repeticiones independientes tras elegir la normalización por su máximo local. De 288 capturas objetivo, 56 alcanzaron el filtro PSS y 50 tenían ventana nominal evaluable. De 96 controles, 17 alcanzaron PSS y 16 tenían ventana nominal. No hubo adquisición global ni intento de MIB.

La medición Q congela el pico primario grueso más alto y compara 168 secuencias locales SF0 FDD normal. El criterio descriptivo exige métrica de al menos 0,40 y margen frente al segundo candidato de al menos cero. No certifica una celda. En los 24 ejemplos sintéticos de menor ruido el pico aislado acertó 15 veces y la selección completa 24. En 13 casos con ganador original SF0 FDD normal se verificó igualdad de la métrica nominal con tolerancia de 0,00001. Se probaron también ruido alto, energía cero y ventana ausente.

| Serie | Pares válidos | Mejora con normalización | Diferencia mediana | Máximo normalizado | Superan criterio local |
|---|---:|---:|---:|---:|---:|
| Inicial | 32 | 25 | +0,0188 | 0,4044 | 1 |
| Controles | 16 | 11 | +0,0092 | 0,1093 | 0 |
| Repetición | 18 | 14 | +0,0207 | 0,3204 | 0 |

La fase alterna y la corrección gruesa tuvieron diferencias medianas inferiores a 0,002 en valor absoluto en las series objetivo. Maximizar entre nueve ventanas también elevó los controles. La mediana del cociente de energías SSS/PSS fue 0,988 al inicio y 1,052 en repetición. Incluye ruido e interferencias y no mide la potencia de la señal deseada por separado.

Cada línea Q indica barrido, correlación PSS, energía media por tono PSS y SSS y uniformidad del producto. Sigue una cuadrícula de nueve pares de desplazamientos de −1 a +1 muestras, primero PSS y después SSS. Dentro de cada par se informan base, fase alterna y frecuencia gruesa. Cada cuarteto muestra métrica y margen originales y con tonos permutados. N aplica normalización en la ventana nominal. −1 indica ausencia de métrica. Si falta una de las tres ventanas primarias se excluye esa fase. Los datos no incluyen identidades.

Ejecutar python analiza.py para reproducir los agregados y tests/probar.cmd desde una carpeta de compilación para el banco MSVC. Se usa la FFT de contraste_sf5 en PC. Para ESP32-S3 aplicar overlay sobre NoModem c47d28d62d4e1b0a96826e987c8fd857d81acecb y compilar apps/cell_scan con ESP-IDF 5.5.3. UART0 a 115200, órdenes del JSON terminadas en LF tras READY. Solo recepción. Los eventos son acumulados desde el inicio.
