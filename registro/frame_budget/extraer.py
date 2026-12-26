"""Extrae literalmente las dos definiciones del banco sin enlazar el resto de NAS."""
from pathlib import Path
import re

base = Path(__file__).resolve().parents[3] / "NoModem/components/lte_ue"


def definition(filename, signature):
    # Las llaves de cierre de estas dos funciones empiezan en la primera columna.
    source = (base / filename).read_bytes()
    found = re.findall(rb"^" + re.escape(signature) + rb"\(.*?^\}", source, re.M | re.S)
    if len(found) != 1:
        raise RuntimeError("Firma ambigua o ausente")
    return found[0]


Path("build/frame.c").write_bytes(b"\n".join([
    b"/* SPDX-License-Identifier: AGPL-3.0-or-later */",
    b"#include <errno.h>\n#include <stdint.h>\n#include <string.h>",
    definition("s3_lte_dl.h", b"static inline void write_bits"),
    definition("s3_lte_nas.c", b"int s3_lte_rrc_ul_information_transfer"),
    b"",
]))
