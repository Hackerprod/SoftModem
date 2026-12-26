#!/bin/bash
# Configura Open5GS como red de prueba 001/01 y ejecuta los ensayos. Solo en una maquina virtual desechable.
# Requiere open5gs, mongod, mongosh, pycrate, gcc y el modulo sctp. Ejecutar como root desde registro/pruebas.
set -euo pipefail
cd "$(dirname "$0")"
[ "$(systemd-detect-virt)" != none ] || { echo "Solo en maquina virtual" >&2; exit 1; }
modprobe sctp

if [ ! -f /etc/open5gs/mme.yaml.original ]; then
    cp /etc/open5gs/mme.yaml /etc/open5gs/mme.yaml.original
fi
python3 - <<'E'
import re
s = open("/etc/open5gs/mme.yaml.original").read()
s = re.sub(r"mcc: *\d+", "mcc: 001", s)
s = re.sub(r"mnc: *\d+", "mnc: 01", s)
# Cifrado obligatorio para que el ensayo lo ejerza, y registro con identificadores de sesion.
s = re.sub(r"ciphering_order *: *\[.*?\]", "ciphering_order : [ EEA2, EEA1, EEA0 ]", s)
s = re.sub(r"(path: /var/log/open5gs/mme.log)", r"\1\n  level: debug", s)
open("/etc/open5gs/mme.yaml", "w").write(s)
E
# El paquete no da al servicio permiso sobre la interfaz que crea systemd-networkd.
mkdir -p /etc/systemd/system/open5gs-upfd.service.d
printf '[Service]
User=root
Group=root
' > /etc/systemd/system/open5gs-upfd.service.d/lab.conf
systemctl daemon-reload
systemctl reset-failed 'open5gs-*' || true
systemctl restart open5gs-hssd open5gs-pcrfd open5gs-sgwcd open5gs-sgwud open5gs-smfd open5gs-upfd open5gs-mmed

mongosh --quiet open5gs --eval '
const ambr = {downlink: {value: 1, unit: 2}, uplink: {value: 1, unit: 2}};
db.subscribers.replaceOne({imsi: "001010000000001"}, {
  schema_version: NumberInt(1), imsi: "001010000000001", msisdn: [], imeisv: [], mme_host: [], mme_realm: [], purge_flag: [],
  security: {k: "465b5ce8b199b49faa5f0a2ee238a6bc", op: null, opc: "cd63cb71954a9f4e48a5994e37a02baf", amf: "8000", sqn: NumberLong("1000")},
  ambr, access_restriction_data: 32, network_access_mode: 0, subscriber_status: 0, operator_determined_barring: 0, subscribed_rau_tau_timer: 12,
  slice: [{sst: 1, default_indicator: true, session: [{name: "go.mono", type: 1, ambr, pcc_rule: [],
    qos: {index: 9, arp: {priority_level: 8, pre_emption_capability: 1, pre_emption_vulnerability: 1}}}]}], __v: 0
}, {upsert: true})' >/dev/null

gcc -std=gnu11 -Wall -Wextra -Werror -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -o cliente \
    cliente.c ../nas_ue.c ../nas_crypto.c ../../nas/nas_auth.c ../../autenticacion/aka.c ../../autenticacion/aes128.c
[ -f /tmp/lab.pem ] || openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj /CN=lab -addext "subjectAltName=IP:10.45.0.1" \
    -keyout /tmp/lab.pem -out /tmp/lab.crt 2>/dev/null
grep -q CERTIFICATE /tmp/lab.pem || cat /tmp/lab.crt >> /tmp/lab.pem
for _ in $(seq 60); do ip -4 addr show ogstun | grep -q 10.45.0.1 && break; sleep 0.5; done
sleep 5
systemctl is-active open5gs-{hssd,pcrfd,sgwcd,sgwud,smfd,upfd,mmed} >/dev/null || { systemctl --failed; exit 1; }
exec python3 -u red.py "${1:-todo}"
