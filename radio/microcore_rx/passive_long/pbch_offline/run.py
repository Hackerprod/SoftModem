"""Offline PBCH soft-symbol test using literal AGPL receiver fragments."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

from vectors import HERE, FIELDS

FILES=dict(dl="components/lte_phy/dl_rar.c",seq="components/lte_phy/sequence.c",
           mib="components/lte_phy/include/esp_sdr/dl_decode.h",
           state="third_party/srsran/include/srsran/phy/common/sequence.h",
           policy="main/confirmation.h",pin="third_party/srsran/UPSTREAM.txt")
HEAD=r"""
// SPDX-FileCopyrightText: Copyright (C) 2013-2026 Software Radio Systems Limited
// SPDX-License-Identifier: AGPL-3.0-or-later
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <math.h>
#define SRSRAN_API
"""
ENTRY=r"""
static int decode(unsigned PCI,const float soft[480],struct esp_sdr_mib *mib)
{
    memset(mib,0,sizeof(*mib));
    uint64_t tb[120]={0};
    float seq[480]={0},acc[120]={0};
"""
MAIN=r"""
int main(void)
{
    char symbols[481];
    unsigned PCI,index;
    while (scanf_s("%u %u %480s",&index,&PCI,symbols,(unsigned)sizeof(symbols))==3) {
        struct esp_sdr_mib m;
        float soft[480]={0};
        if (strlen(symbols)!=480 || PCI>=504) return 3;
        for (int k=0;k<480;k++) {
            if (symbols[k]=='+') soft[k]=1.0f;
            else if (symbols[k]=='-') soft[k]=-1.0f;
            else if (symbols[k]!='0') return 4;
        }
        int raw=decode(PCI,soft,&m);
        printf("%u %d %d %d %d %d %d %d %d\n",index,raw,m.ok,m.nprb,
               m.phich_ext,m.phich_res,m.sfn,m.ports,(int)usable(&m));
    }
    return ferror(stdin)?5:0;
}
"""


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def digest(data):
    return sha256(data).hexdigest()


def source(root):
    """Extract exact bytes, including original line endings. No decoder edits."""
    data={k:(root/name).read_bytes() for k,name in FILES.items()}
    fragments={}

    def part(label,key,start,stop,after=None):
        s=data[key]
        pos=0
        if after:
            require(s.count(after)==1,after)
            pos=s.index(after)
        require(s[pos:].count(start)==1,start)
        begin=s.index(start,pos)
        end=s.index(stop,begin)+len(stop)
        chunk=s[begin:end]
        fragments[label]=dict(file=FILES[key],first_line=s.count(b"\n",0,begin)+1,
                              last_line=s.count(b"\n",0,end)+1,sha256=digest(chunk))
        return chunk

    # End the two multi-function slices at their named final functions.
    def through(label,key,first,last):
        s=data[key]
        require(s.count(first)==s.count(last)==1,label)
        stop=s.index(b"\n}",s.index(last))+2
        return part(label,key,first,s[s.index(last):stop])

    state_end=data["state"].index(b"} srsran_sequence_state_t;")
    state_start=data["state"].rindex(b"typedef struct SRSRAN_API {",0,state_end)
    blocks=[HEAD.encode(),
            part("state","state",data["state"][state_start:state_end],b"} srsran_sequence_state_t;"),
            part("mib","mib",b"struct esp_sdr_mib {",b"};"),
            part("policy","policy",b"static inline bool usable(",b"\n}"),
            through("gold","seq",b"#define SEQUENCE_SEED_LEN",b"void srsran_sequence_state_gen_f("),
            through("conv","dl",b"static const uint8_t CONV_PERM[32]",b"static bool tb_viterbi("),
            part("crc","dl",b"static unsigned dl_crc16(",b"\n}"),
            ENTRY.encode(),
            part("tail","dl",b"srsran_sequence_state_t st;",b"\n}",b"DL_COLD int MIB_DECODE("),
            MAIN.encode()]
    require(b"return 0;" in blocks[-2],"Missing raw failure")
    unit=b"\n".join(blocks)
    return unit,dict(root=str(root),inputs={FILES[k]:digest(v) for k,v in data.items()},
                     upstream=data["pin"].decode("utf-8").splitlines()[:2],
                     license="AGPL-3.0-or-later",fragments=fragments,harness_sha256=digest(unit))


def frozen():
    """Use only the original preregistered test inputs."""
    protocol=json.loads((HERE/"protocol.json").read_text())
    data=(HERE/"vectors.jsonl").read_bytes()
    require(digest(data)==protocol["vectors_sha256"],"Vectors changed")
    require(digest((HERE/"vectors.py").read_bytes())==protocol["generator_sha256"],"Generator changed")
    cases=[json.loads(line) for line in data.splitlines()]
    require(len(cases)==protocol["count"] and all(c["index"]==i for i,c in enumerate(cases)),"Case order")
    return cases,protocol


def run(root):
    cases,protocol=frozen()
    unit,provenance=source(root)
    compiler=shutil.which("cl")
    require(compiler,"Use an MSVC developer shell")
    flags=["/std:c11","/Od","/W4","pbch.c","/Fe:pbch.exe"]
    stdin="".join(f"{c['index']} {c['decoder']} {c['soft']}\n" for c in cases)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        (path/"pbch.c").write_bytes(unit)
        build=subprocess.run([compiler,*flags],cwd=tmp,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        log=build.stdout.decode("mbcs",errors="replace")
        require(build.returncode==0,log)
        started=datetime.now(timezone.utc).isoformat()
        out=subprocess.check_output([str(path/"pbch.exe")],input=stdin.encode("ascii"),cwd=tmp)
    lines=out.splitlines()
    require(len(lines)==len(cases),"Truncated results")
    details=[]
    totals={}
    for i,(case,line) in enumerate(zip(cases,lines)):
        index,*values=map(int,line.split())
        require(index==i and len(values)==len(FIELDS),"Output order")
        observed=dict(zip(FIELDS,values))
        mismatch=[k for k in FIELDS if case["expected"][k]!=observed[k]]
        decoded=observed["sfn"]%4 if observed["raw"]==1 else None
        early=decoded is not None and case["segment"] is not None and decoded<case["segment"]
        row={k:v for k,v in case.items() if k!="soft"}
        row.update(observed=observed,decoded_segment=decoded,earlier_segment=early,differences=mismatch)
        details.append(row)
        counts=totals.setdefault(case["kind"],Counter())
        counts.update(n=1,raw=observed["raw"],usable=observed["usable"],
                      earlier=int(early),disagreements=int(bool(mismatch)))
    result="".join(json.dumps(row,sort_keys=True)+"\n" for row in details).encode("ascii")
    (HERE/"results.jsonl").write_bytes(result)
    summary=dict(protocol=protocol,started_utc=started,source=provenance,compiler=compiler,
                 compiler_sha256=digest(Path(compiler).read_bytes()),build_log=log,flags=flags,
                 python=platform.python_version(),platform=platform.platform(),
                 runner_sha256=digest(Path(__file__).read_bytes()),result_sha256=digest(result),
                 totals=totals,disagreements=[r for r in details if r["differences"] or r["earlier_segment"]])
    (HERE/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(totals,indent=2))
    return int(bool(summary["disagreements"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=Path("D:/SkynetScratch/mcrx01"))
    sys.exit(run(parser.parse_args().root))
