# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lee y guarda las tramas STEP de tres etapas sin validar su contenido."""
import hashlib
import json
import re
import sys

import fine_host
import phase_host

ORDER = '2323'
INVERSE = '0011'
EARLY_SHA256 = 'b9fbfadf8eb6e34b17cd083117eb1a49e6799b8bc79135bc66af5e18ff6f0e15'
PACKET = re.compile(rb'(C1|F1|Y1) ([A-Za-z0-9+/]+={0,2})')
PACKET_LENGTHS = {'C1': 96, 'F1': 112, 'Y1': 140}
COPIES = {'C1': 96, 'F1': 32, 'Y1': 208}
CLOSE = re.compile(rb'(C1END|F1END|Y1END) count=(0|[1-9][0-9]*) err=(0|[1-9][0-9]*)')
STAGES = ('coast', 'focal', 'transport')
TAGS = ('C1', 'F1', 'Y1')


class _StepDone(Exception):
    """Sentinela privada para terminar el lector al llegar al MIB agregado."""


class StepReader:
    """Conserva solo paquetes base64 y cierres en el orden C1, F1, Y1."""
    def __init__(self, row):
        self.row = row
        self.stage = 0
        self.closed = [False, False, False]
        self.row['unexpected'] = []
        for name in STAGES:
            self.row[name] = {'packets': [], 'count': 0, 'err': 0}

    def consume(self, line):
        """Registra una linea de protocolo o anota su desorden sin guardarla."""
        if line.startswith(b'MIB '):
            return all(self.closed)
        if line.startswith((b'ERR', b'Guru', b'assert', b'READY', b'ESP-ROM')):
            self.row['unexpected'].append('device error')
            return False
        match = PACKET.fullmatch(line)
        if match:
            tag = match[1].decode('ascii')
            if len(match[2]) != PACKET_LENGTHS[tag]:
                self.row['unexpected'].append('packet length')
                return False
            if self.stage >= len(TAGS) or self.closed[self.stage] or tag != TAGS[self.stage]:
                self.row['unexpected'].append('packet order')
            elif len(self.row[STAGES[self.stage]]['packets']) >= COPIES[tag]:
                self.row['unexpected'].append('packet limit')
            else:
                self.row[STAGES[self.stage]]['packets'].append(match[2].decode('ascii'))
            return False
        match = CLOSE.fullmatch(line)
        if match:
            tag = match[1].decode('ascii')[:-3]
            if self.stage >= len(TAGS) or tag != TAGS[self.stage] or self.closed[self.stage]:
                self.row['unexpected'].append('close order')
                return False
            if max(int(match[2]), int(match[3])) > 0xffffffff:
                self.row['unexpected'].append('close range')
                return False
            saved = self.row[STAGES[self.stage]]
            saved['count'], saved['err'] = int(match[2]), int(match[3])
            self.closed[self.stage] = True
            self.stage += 1
            return False
        # Descartar texto libre y registrar formatos inesperados del protocolo.
        if line.startswith((b'C1', b'F1', b'Y1')):
            self.row['unexpected'].append('unexpected format')
        return False


def run(port, image, out):
    """Aplica el orden STEP al recolector existente y conserva solo registros permitidos."""
    from pathlib import Path
    image_path = Path(image)
    if image_path.name != 'early.bin' or Path(out).name != 'stepcheck.json':
        raise ValueError('se requieren early.bin y stepcheck.json')
    if hashlib.sha256(image_path.read_bytes()).hexdigest() != EARLY_SHA256:
        raise ValueError('early.bin SHA256 mismatch')
    original_order, original_inverse = fine_host.ORDER, fine_host.INVERSE
    original_session = phase_host.session
    original_report = phase_host.report
    original_records = None

    def collect(stream, row, cd):
        reader = StepReader(row)
        row['inv'] = int(INVERSE[row['index'] - 1])

        def records(source, start):
            for line in original_records(source, start):
                reader.consume(line)
                if line.startswith(b'MIB '):
                    if all(reader.closed):
                        raise _StepDone()
            yield from ()

        # Los registros auxiliares de PROBE y diagnosticos se drenan sin exponerlos
        # al parser de PHASE, que espera un esquema distinto.

        cd.records = records
        try:
            original_session(stream, row, cd)
        except _StepDone:
            row['status'] = 'recorded'
            return

    def wrapped_run(*args):
        nonlocal original_records
        import collect_dual as cd
        original_records = cd.records
        old_session = phase_host.session
        old_report = phase_host.report
        phase_host.session = collect
        phase_host.report = report
        try:
            return fine_host.run(*args)
        finally:
            cd.records = original_records
            phase_host.session = old_session
            phase_host.report = old_report
    fine_host.ORDER, fine_host.INVERSE = ORDER, INVERSE
    try:
        return wrapped_run(port, str(image_path), out)
    finally:
        fine_host.ORDER, fine_host.INVERSE = original_order, original_inverse
        phase_host.session = original_session
        phase_host.report = original_report


def report(path):
    """Resume intentos guardados sin reinterpretar las tramas como resultados PBCH."""
    from pathlib import Path
    data = json.loads(Path(path).read_text())
    okay = len(data.get('sessions', [])) == len(ORDER)
    for row in data.get('sessions', []):
        recorded = row.get('status') == 'recorded'
        okay = okay and recorded
        print('session', row.get('index'), 'mode', row.get('mode'), row.get('status'),
              'C1/F1/Y1', *(row.get(name, {}).get('count', 0) for name in STAGES))
    return 0 if okay else 1


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('step_host.py PORT early.bin stepcheck.json')
    sys.exit(run(*sys.argv[1:]))
