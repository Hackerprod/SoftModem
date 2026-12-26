# SPDX-License-Identifier: AGPL-3.0-or-later
"""Confirma la reserva interna y la secuencia de pruebas fisicas de SPAN."""
from contextlib import redirect_stdout
from pathlib import Path
import hashlib
import io
import sys

from quality_metrics import require
from span_metrics import inspect

PREVIOUS = {'reservehold':'reserve','reserve':'reservecheck'}


def check_elf(binary, staging):
    """Comprobar el tipo real del receptor, el simbolo y la region en cada imagen."""
    from elftools.elf.elffile import ELFFile
    elf = staging / binary.stem / (binary.stem+'.elf')
    raw = binary.read_bytes()
    require(raw[176:208] == hashlib.sha256(elf.read_bytes()).digest()
            and raw[-32:] == hashlib.sha256(raw[:-32]).digest(), 'image and ELF differ')
    with elf.open('rb') as fp:
        target=ELFFile(fp)
        require(target['e_machine']=='EM_XTENSA','wrong target')
        symbols=target.get_section_by_name('.symtab')
        storage=symbols.get_symbol_by_name('span_rx') or []
        require(len(storage)==1 and not symbols.get_symbol_by_name('span_rx_decoder'),
                'missing unique static storage')
        sym=storage[0]
        size=sym['st_size']
        start=sym['st_value']
        section=target.get_section(sym['st_shndx'])
        require(sym['st_info']['type']=='STT_OBJECT' and sym['st_info']['bind']=='STB_LOCAL'
                and section.name=='.dram0.bss' and section['sh_flags'] & 3 == 3
                and section['sh_addr']<=start and start+size<=section['sh_addr']+section['sh_size']
                and start%16==0 and size>=7200, 'wrong storage layout')
        sizes=set()
        for cu in target.get_dwarf_info().iter_CUs():
            src=cu.get_top_DIE().attributes.get('DW_AT_name')
            if not src or not src.value.endswith((b'dl_rar.c', b'turbodecoder.c')):
                continue
            for die in cu.iter_DIEs():
                name=die.attributes.get('DW_AT_name')
                if die.tag=='DW_TAG_typedef' and name and name.value==b'srsran_tdec_t':
                    actual=die.get_DIE_from_attribute('DW_AT_type')
                    sizes.add(actual.attributes['DW_AT_byte_size'].value)
        require(sizes=={size},'storage size mismatch')
        print('storage',binary.stem,section.name,size,'aligned',start%16==0)
    return True


def audit(path, staging=None):
    """Conservar la prueba rechazada aparte de la nueva serie de tres etapas."""
    kind=path.stem
    require(kind in set(PREVIOUS)|{'reservecheck'}, 'unknown stage')
    if kind in PREVIOUS:
        with redirect_stdout(io.StringIO()):
            valid=audit(path.with_name(PREVIOUS[kind]+'.json'),staging)
        require(valid,'previous stage failed')
    if staging:
        check_elf(path.with_suffix('.bin'), staging)
    return inspect(path,kind)


if __name__=='__main__':
    if len(sys.argv) not in (2,3):
        sys.exit('reserve_metrics.py record.json [staging] | image.bin staging')
    target=Path(sys.argv[1])
    stage=Path(sys.argv[2]) if len(sys.argv)==3 else None
    if target.suffix=='.bin':
        require(stage is not None,'provide staging directory')
        check_elf(target, stage)
    else:
        sys.exit(0 if audit(target,stage) else 2)
