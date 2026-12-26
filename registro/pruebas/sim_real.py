"""Alta con el perfil SoftSIM real contra el Open5GS aislado. Demuestra que el formato del proveedor funciona con el
modulo; no demuestra que el proveedor acepte la SIM. Claves por stdin, nunca en la salida. Las borra al terminar."""
import json
import sys

import red

profile = json.load(sys.stdin)
imsi, k, opc = profile["imsi"], profile["ki"], profile["opc"]
state = "/tmp/sqn-real"
red.clean(state)
red.database('const s=db.subscribers.findOne({imsi:"%s"}); delete s._id; s.imsi="%s"; s.security.k="%s"; s.security.opc="%s";'
             'db.subscribers.replaceOne({imsi:s.imsi},s,{upsert:true})' % (red.IMSI, imsi, k, opc))
good = 0
try:
    station, client = red.Station(), red.Client(state, imsi, k, opc)
    for number in range(10):
        if number == 5:
            client.kill()
            client.start()
        link = red.Connection(station, client)
        good += link.attach() and link.last["kenb"] == link.kenb and link.ping()
        link.detach() if link.last.get("ip") else link.lose_radio()
    client.kill()
finally:
    red.database('db.subscribers.deleteOne({imsi:"%s"})' % imsi)
    red.clean(state)
sys.exit(not red.check("alta con la SoftSIM real en el laboratorio", good == 10, "%d de 10" % good))
