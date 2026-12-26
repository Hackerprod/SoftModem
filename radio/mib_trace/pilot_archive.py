# SPDX-License-Identifier: AGPL-3.0-or-later
"""Verifica la evidencia local de pilotos, sin abrir el puerto ni ejecutar firmware."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
BASE = ('D7257CF1516FE7807C9FC47E6D1D53008BF44E5631D6D0D6A96666536C4AA4D4',
        '15BF5B2EB397643A3D2E6D2D5DD36C2F97E10C662A8A23C16D0912B48123CBF3')
IMAGE_ALIASES = {'quality_check': 'quality', 'follow_repeat': 'follow', 'balance': 'scratch',
                 'trclose': 'truth', 'boundarycheck': 'boundary', 'tonecheck': 'tone',
                 'confirmcheck': 'confirm',
                 'solocheck': 'solo',
                 'soloarenacheck': 'soloarena',
                 'anglecheck': 'angle', 'angle_a': 'angle', 'angle_b': 'angle',
                 'gaincheck': 'gain',
                 'twincheck': 'twin',
                 'midpointcheck': 'midpoint',
                 'pacedcheck': 'paced', 'paced_a': 'paced', 'paced_b': 'paced',
                 'coastcheck': 'coast',
                 'tidecheck': 'coast', 'tide_a': 'coast', 'tide_b': 'coast',
                 'focalcheck': 'focal',
                 'buoycheck': 'buoy', 'buoy_a': 'buoy', 'buoy_b': 'buoy',
                 'prismcheck': 'prism', 'prism_a': 'prism', 'prism_b': 'prism',
                 'sevencheck': 'seven',
                 'earlycheck': 'early'}
GENERATORS = {'sfprobe': 'probe'}


def digest(path):
    """Calcula el resumen solo de archivos regulares del ensayo."""
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def inspect_record(path, stage, seen):
    """Verifica archivo, ELF, fuente regenerada y el recuento real de reinicios."""
    label = path.stem
    tag = IMAGE_ALIASES.get(label, label)
    data = json.loads(path.read_text(encoding='utf8'))
    image = ROOT / (tag + '.bin')
    raw = image.read_bytes()
    if data['sha256'].upper() != digest(image) or raw[0] != 233:
        raise ValueError('Imagen distinta en ' + label)
    if raw[-32:] != hashlib.sha256(raw[:-32]).digest():
        raise ValueError('Digest interno de imagen ' + tag)
    if stage and tag not in seen:
        saved = stage / tag
        if raw[176:208] != hashlib.sha256((saved / (tag + '.elf')).read_bytes()).digest():
            raise ValueError('ELF distinto en ' + tag)
        generator = ROOT / ('make_' + GENERATORS.get(tag, tag) + '.py')
        with TemporaryDirectory() as tmp:
            # Los dos destinos son nuevos. La compilacion original se conserva.
            dest = [Path(tmp) / key for key in ('app_main.c','dl_rar.c')]
            subprocess.run([sys.executable, '-B', str(generator), str(stage/'dual.c'),
                            str(stage/'dual-dl.c'), *map(str,dest)], cwd=ROOT, check=True)
            for file in dest:
                if file.read_bytes() != (saved / file.name).read_bytes():
                    raise ValueError('Diferencia en ' + tag + '/' + file.name)
    rows = data['sessions']
    if len(rows) != len(data['order']) or any(s['index'] != i+1 for i,s in enumerate(rows)):
        raise ValueError('Reinicios no identificados en ' + label)
    seen.add(tag)
    valid = sum(s['status']=='complete' for s in rows)
    print(label, 'records', valid, '/', len(rows), 'image', tag)
    return valid, len(rows)


def verify(manifest, stage=None):
    """Verifica el inventario registrado. Un ensayo rechazado tambien es evidencia."""
    if stage:
        for name, expected in zip(('dual.c', 'dual-dl.c'), BASE):
            if digest(stage / name) != expected:
                raise ValueError('Fuente base distinta ' + name)
    files = {}
    for line in manifest.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():
            continue
        signature, name = line.split('  ', 1)
        file = ROOT / name
        if (not file.is_file() or file.resolve().parent != ROOT or file.name != name
                or name in files or digest(file) != signature.upper()):
            raise ValueError('Fallo de inventario ' + name)
        files[name] = file
    seen = set()
    totals = [inspect_record(file, stage, seen) for file in files.values() if file.suffix=='.json']
    if not totals or any(t + '.bin' not in files for t in seen):
        raise ValueError('Inventario incompleto')
    complete, scheduled = [sum(v) for v in zip(*totals)]
    print('archive OK', len(files), 'files', len(seen), 'images',
          complete, '/', scheduled, 'complete records', 'staged checks', bool(stage))


if __name__ == '__main__':
    os.chdir(ROOT)
    if len(sys.argv) not in (1, 2):
        sys.exit('pilot_archive.py [staging-directory]')
    verify(ROOT/'PILOTS.sha256', Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None)
