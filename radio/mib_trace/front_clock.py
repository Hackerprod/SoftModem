"""Compare reference edge timing with carrier estimates in fixed 30 s windows."""
from pathlib import Path
from statistics import median
from math import floor
import sys,json

def timing(trace):
    # Invert the reported sample coordinate on the original two-phase grid.
    points=[]
    for r in trace:
        if r['stage']!=4 or not 0<=r['peak_start']<=640:continue
        raw=15+8*floor(((r['peak_start']/.064+104000)/15-15)/8+.5)
        edge=r['elapsed']+raw*15-104000
        points.append((r['frame'],edge-r['frame']*2400000,r['measured_mhz']/1000))
    if len(points)<3:return None
    # Median pairwise slope reduces time quantization and isolated outliers.
    slope=median((y2-y)/(x2-x) for k,(x,y,_) in enumerate(points) for x2,y2,_ in points[k+1:])/2.4
    return len(points),round(slope,4),round(median(p[2] for p in points),1)

def report(s):
    t=[r for r in s['trace'] if r['arm']==1]
    print('k n timing_ppm PSS_Hz median_abs_err validF')
    for k in range(0,360,60):
        w=t[k:k+60]
        v=timing(w)
        if v:
            e=[abs(r['pred']-r['peak_start']) for r in w if r['stage']==4 and 0<=r['pred']<=640]
            print(k,*v,median(e) if e else '-',sum(bool(r['valid']&1) for r in w))
if __name__=='__main__':
    for p in sys.argv[1:]:
        for s in json.loads(Path(p).read_text())['sessions']:
            if s['status']=='complete':report(s)

