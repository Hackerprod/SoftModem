"""Valida coherencia interna de una exportacion anonimizada."""
import ipaddress
import json
import sys


def exigir(condicion):
    """Rechaza datos ambiguos sin imprimir el contenido de entrada."""
    if not condicion:
        raise ValueError()


def objeto(pares):
    """Impide que JSON oculte campos repetidos."""
    salida = dict(pares)
    exigir(len(salida) == len(pares))
    return salida


def entero(valor):
    return type(valor) is int and valor > 0


def observacion(dato):
    """Cada extremo debe confirmar la misma sesion y direccion anonimizada."""
    if dato is None:
        return None
    exigir(type(dato) is dict and dato.keys() == {"sesion", "ip"})
    exigir(entero(dato["sesion"]) and type(dato["ip"]) is str and "%" not in dato["ip"])
    ip = ipaddress.ip_address(dato["ip"])
    exigir(not (ip.is_unspecified or ip.is_loopback or ip.is_multicast or ip.is_link_local))
    return dato["sesion"], ip


def evaluar(documento):
    """Cuenta intentos finales en orden y conserva solo la racha vigente."""
    exigir(type(documento) is dict and documento.keys() == {"origen", "cliente", "intentos"})
    origen, cliente = documento["origen"], documento["cliente"]
    exigir(origen in ("sintetico", "laboratorio") and cliente in ("propio", "srsue"))
    exigir(type(documento["intentos"]) is list)
    vistos, sesiones = {}, set()
    racha = reinicios = fallos = duplicados = 0
    ultimo = 0
    for fila in documento["intentos"]:
        exigir(type(fila) is dict and fila.keys() == {
            "id", "estado", "ue", "nucleo", "reinicio_ms", "recuperacion_ms", "fin_ms"})
        numero = fila["id"]
        exigir(entero(numero) and fila["estado"] in ("alta", "fallo"))
        ue, nucleo = observacion(fila["ue"]), observacion(fila["nucleo"])
        inicio, vuelta, fin = fila["reinicio_ms"], fila["recuperacion_ms"], fila["fin_ms"]
        exigir(entero(fin) and (inicio is None or entero(inicio)))
        exigir(vuelta is None or entero(vuelta))
        if numero in vistos:
            exigir(vistos[numero] == fila)
            duplicados += 1
            continue
        exigir(numero == len(vistos) + 1 and fin > ultimo)
        exigir(inicio is None or ultimo < inicio < fin)
        exigir(vuelta is None or (inicio is not None and inicio < vuelta <= fin))
        vistos[numero] = fila
        ultimo = fin
        valido = (fila["estado"] == "alta" and ue is not None and ue == nucleo
                  and ue[0] not in sesiones and (inicio is None or vuelta is not None))
        if ue and ue == nucleo:
            sesiones.add(ue[0])
        if not valido:
            racha = reinicios = 0
            fallos += 1
        else:
            racha += 1
            reinicios += int(inicio is not None)
    cumple = racha >= 50 and reinicios >= 10
    return dict(origen=origen, cliente=cliente, racha=racha, reinicios=reinicios,
                fallos=fallos, duplicados=duplicados, umbrales=cumple,
                candidato_revision=cumple and origen == "laboratorio" and cliente == "propio",
                red_acreditada=False)


if __name__ == "__main__":
    try:
        print(json.dumps(evaluar(json.load(sys.stdin, object_pairs_hook=objeto)), indent=2))
    except (ValueError, RecursionError, OSError):
        sys.exit("Exportacion invalida")
