# Protocolo previo al ensayo de recentrado

Dos reinicios, orden AB con desplazamiento 0 y BA con +40 kHz. Un intento por ajuste incluso si no adquiere. Si falta adquisicion se admite una repeticion exploratoria por ajuste fallido, siempre por separado. Recepcion pasiva, sin guardar IQ. A fijo, B dinamico. Cada brazo tiene 366 citas cada 50 tramas, intercaladas con separacion de 25 tramas. No son muestras identicas. Misma adquisicion, seguimiento SSS original y decodificacion.

Contar todas las citas, incluidos fallos. Medida principal por brazo desde la cita 4 tras 2 s de arranque, 180 intervalos de un segundo nominal (pares consecutivos), cierre en la cita 364 y reserva 365. Desde frio usar 0..359 y cierre 360. Verificar duracion real, listar 360..365. Continuidad exige confirmacion proyectada en cada segundo y cierre. Mejora relativa repetida exige mas confirmaciones proyectadas en ambas sesiones y cierre dinamico. Separar referencias, CRC, validez, confirmacion directa y proyectada, huecos y recuperaciones. No atribuir causalidad exclusiva ni equiparar con enlace celular.

## Second paired diagnostic, selected after the AB loss

Keep CENTER_PROTOCOL for two new resets AB and BA. Compare fixed residual and refined signed PSS frequency on the same capture for both direct and predicted starts. Rotate decode order. Count all opportunities and eligible pairs separately. Refined frequency requires stage 4. Report discordant confirmations, missed deadlines, cold and warm coverage and end points. Require both runs to meet the original 180/180 and endpoint for continuous service. This is a new exploratory test, not a replacement for the original two.
