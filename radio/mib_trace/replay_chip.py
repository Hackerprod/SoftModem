"""Independently recompute predicted positions from relative telemetry, without IQ."""
from statistics import median
from math import floor,ceil
import sys
from audit_chip import check,NA

def nearest(x):
    return floor(x+.5) if x>=0 else ceil(x-.5)

def replay(rows):
    if rows and "peak_start" in rows[0]:
        # Reuse the timing oracle for the independent peak-only trajectory.
        peaks=[]
        count=0
        for r in rows:
            peaks.append(dict(r,pss_start=r["peak_start"],predicted=r["peak_pred"],refs=count))
            count+=int(0<=r["peak_start"]<=640)
        trajectory(peaks, False)
    return trajectory(rows,True)

def trajectory(rows,check_held):
    points=[]
    periods=[]
    predictions=accepted=cal=0
    for r in rows:
        assert r["refs"]==len(points)
        if not r["cap"]: continue
        elapsed=r["elapsed"]
        if elapsed==NA:
            # The initial collector marks elapsed cycles outside int32 as unknown.
            # A suffix with no interval cannot support independent time replay.
            return accepted,predictions,cal
        assert elapsed>=0
        if not check_held:
            pass
        elif points:
            assert r["held"]==r["nominal"]+points[0][2]
        else:
            assert r["held"]==NA
        if periods:
            frame,origin,_=points[-1]
            position=nearest(((r["frame"]-frame)*median(periods)-(elapsed-origin))*.064)
            assert r["predicted"]==position
            predictions+=1
        else:
            assert r["predicted"]==NA
        if r["pss_start"]!=NA:
            # Two interleaved CIC phases give a unique peak for each reported position.
            raw=nearest(((r["pss_start"]/.064+104000)/15-15)/8)*8+15
            assert nearest((raw*15-104000)*.064)==r["pss_start"]
            if 0<=r["pss_start"]<=640:
                boundary=elapsed+15*raw-104000
                if points:
                    f,t,_=points[-1]
                    periods.append((boundary-t)/(r["frame"]-f))
                points.append((r["frame"],boundary,r["pss_start"]-r["nominal"]))
                accepted+=1
        cal=max(cal,r["cal_n"])
    return accepted,predictions,cal

if __name__=="__main__":
    if not __debug__: raise RuntimeError("Assertions required")
    for path in sys.argv[2:]:
        for i,(g,rows,m) in enumerate(check(path,sys.argv[1]),1):
            print(path,i,g,*replay(rows),"frames",sum(r["cap"] for r in rows),"errors",m["errors"],m["decode_errors"])
