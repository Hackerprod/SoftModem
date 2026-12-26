"""Run three consecutive MicroCore calls with one serial link and one RF acquisition."""
import contextlib
import sys
from pathlib import Path

class Log:
    """Flush each serial line to disk while retaining acquisition status."""
    encoding='utf-8'
    def __init__(self,file):
        self.file=file
        self.acquired=False
    def write(self,value):
        if 'PAIR acquired=1' in value:
            self.acquired=True
        return self.file.write(value)
    def flush(self):
        self.file.flush()

def run(core,port,khz,rounds,seed,log,plugin='lte_long'):
    if plugin not in ('lte_long','lte_joint'):
        raise ValueError(plugin)
    sys.path.insert(0,str(Path(core).resolve()))
    from microcore import Link
    with Link(port) as board, Path(log).open('x',encoding='utf-8') as stream:
        # Allow a complete line across multi-second probe intervals.
        board.ser.timeout=6
        output=Log(stream)
        with contextlib.redirect_stdout(output):
            for segment in (1,2,3):
                print('SEGMENT',segment,flush=True)
                result=board.request('run',plugin,khz,rounds,seed,segment)
                print(result,flush=True)
                if result!='CODIGO 0':
                    raise RuntimeError(result)
                if not output.acquired:
                    break

if __name__=='__main__':
    run(*sys.argv[1:])
