# Ensayos de recepción PBCH del 22 de diciembre de 2026

**2165 MHz y su ajuste de +20 kHz** dieron cuatro MIB confirmados en cinco ensayos y 10 de 10 coincidencias PSS a 40 MS/s. En **2181 MHz y su ajuste de +20 kHz** hubo dos confirmaciones en cuatro ensayos y ninguna coincidencia en ocho sondas. La separación de 16 MHz y el contraste al cambiar de tasa apuntan a una imagen espectral de 2165 MHz en 2181 MHz. Es una explicación probable, sin certeza sobre el origen.

| Sintonía en MHz | Ensayos | Ráfagas | PSS a 40 MS/s, aciertos/sondas | Intentos PBCH | CRC válidos | MIB confirmados |
|---|---:|---:|---:|---:|---:|---:|
| 2165 | 4 | 162 | 8/8 | 17 | 6 | 3 |
| 2165,020 | 1 | 36 | 2/2 | 2 | 2 | 1 |
| 2181 | 3 | 162 | 0/6 | 14 | 2 | 1 |
| 2181,020 | 1 | 60 | 0/2 | 4 | 2 | 1 |
| 2197 | 1 | 30 | 0/2 | 6 | 1 | 0 |
| Otras cinco sintonías sin SSS fuerte | 5 | 180 | Sin sondas | 0 | 0 | 0 |
| **Total** | **15** | **630** | **10/20** | **43** | **13** | **6** |

De los 16 comandos en [ensayos.json](ensayos.json) se excluyó de los totales de recepción la salida truncada de 2165,020 MHz a las 19:09:51 UTC. Hubo 97 detecciones PSS fuertes, 34 SSS fuertes y cero errores informados en los ensayos completos. Cada confirmación exigió dos CRC válidos en capturas distintas con avance de SFN coherente y los mismos parámetros. Las seis indicaron 50 PRB y cuatro puertos. El CRC aislado de 2197 MHz quedó sin confirmar.

Tras cada comando se consultó `getThingEvents` desde las 19:02:50 UTC hasta el final del ensayo correspondiente. Las 16 consultas acumulativas devolvieron cero eventos. La recepción pasiva de información pública no demuestra un alta en la red.
