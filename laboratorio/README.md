# Laboratorio local de fase 2B

**Pendiente de validación experimental.** En Windows el inventario devuelve Linux falso y el resto desconocido. Las siete pruebas usan datos sintéticos. Ningún comando inicia componentes, abre conexiones, consulta perfiles o usa radio.

Desde esta carpeta con Python 3.10 o superior y biblioteca estándar, ejecutar en PowerShell o Linux

```sh
python -B preflight.py
python -B -m unittest -v
python -B -c "from test_laboratorio import muestra; import json; print(json.dumps(muestra()))" | python -B evidencia.py
```

La muestra alcanza 50 altas y 10 recuperaciones. Tanto la candidatura a revisión como la acreditación quedan en falso.

## Qué falta comprobar

En Linux, el inventario solo busca ejecutables de Open5GS en directorios habituales, el directorio SCTP de procfs y un dispositivo de caracteres TUN. El control separado busca srsENB, srsUE y el complemento ZeroMQ. Las rutas personalizadas pueden quedar como desconocidas. Falta comprobar permisos efectivos, compatibilidad de versiones, funcionamiento del núcleo y sus dependencias, aislamiento del banco y funcionamiento del control. También falta integrar el cliente propio y obtener registros independientes de ambos extremos.

## Entrada por stdin

Usar únicamente una exportación ya anonimizada por ejecución y cliente. Excluir identificadores reales, secretos y registros originales. El formato cerrado rechaza campos adicionales. Ejemplo de un intento sintético

```json
{
  "origen": "sintetico",
  "cliente": "propio",
  "intentos": [
    {
      "id": 1, "estado": "alta",
      "ue": {"sesion": 1, "ip": "192.0.2.1"},
      "nucleo": {"sesion": 1, "ip": "192.0.2.1"},
      "reinicio_ms": 8, "recuperacion_ms": 9, "fin_ms": 10
    }
  ]
}
```

- Usar un id consecutivo desde 1 por intento, incluidos fallos y vencimientos. Consolidar retransmisiones con el mismo id. Las copias idénticas se ignoran. Los conflictos, huecos y tiempos incoherentes invalidan la exportación.
- Cada extremo aporta un número de sesión seudónimo positivo y único por alta, y una IP anonimizada de forma consistente. La IP puede reutilizarse. Una observación ausente se representa con null. Un estado `fallo`, una discrepancia, una sesión repetida o una observación ausente corta la racha.
- Usar milisegundos enteros positivos sobre un reloj común. El reinicio del cliente debe ocurrir después del cierre anterior y antes de su recuperación, confirmada a más tardar al cierre. Sin reinicio ambos campos quedan en null. Un reinicio sin recuperación corta la racha.
- Se interpretan los 10 reinicios recuperados como parte de la racha final de al menos 50 altas consecutivas. Solo el origen `laboratorio` y cliente `propio` pueden optar a revisión. El control `srsue` se evalúa en otra exportación.

Un JSON no acredita procedencia, integridad ni operación real. Para aceptar la fase queda revisar la serie completa contra las fuentes independientes del cliente y del núcleo, los reinicios y la recuperación observada. El proceso termina con error ante formato inválido. Para una entrada válida se deben consultar los campos del informe.
