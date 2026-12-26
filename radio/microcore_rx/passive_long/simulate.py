"""Build the host-only C experiment in a temporary directory. Emit JSON."""
import csv
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from capture import HERE, ROOT, sha


def simulate():
    """Keep measurement censoring explicit and check the no-drift control."""
    with tempfile.TemporaryDirectory() as folder:
        exe=Path(folder)/"simulate.exe"
        src=HERE/"simulate.c"
        if shutil.which("cl"):
            args=["cl","/nologo","/W4","/std:c11","/O2",str(src),"/Fe:"+str(exe)]
        else:
            args=["cc","-std=c11","-Wall","-Wextra","-O2",str(src),"-lm","-o",str(exe)]
        subprocess.run(args,cwd=folder,stdout=subprocess.PIPE,check=True)
        output=subprocess.check_output([str(exe)],cwd=folder,text=True)
    cases=[]
    for row in csv.DictReader(io.StringIO(output)):
        case={k:(float(v) if k.endswith("_us") or k=="final_ppb" else int(v)) for k,v in row.items()}
        for field in ("first_accepted","reconverged"):
            if not case[field]:
                case[field]=None
        case["suppressed"]=bool(case["suppressed"])
        if case["step_ppb"]==0 and (case["first_accepted"],case["reconverged"])!=(121,123):
            raise ValueError("Constant trajectory control failed")
        cases.append(case)
    return dict(source="synthetic PC",clock_sha256=sha(ROOT/"adapt_clock.h"),
                model_sha256=sha(src),last_reference=178,censored_value=None,cases=cases)


if __name__=="__main__":
    print(json.dumps(simulate(),indent=2,allow_nan=False))
