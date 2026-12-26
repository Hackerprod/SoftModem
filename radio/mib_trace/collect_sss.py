"""Strict aggregate-only serial schema. Capture and reset logic are shared with probe."""
import sys
from collect_probe import TRACE,main

EXTRA={"ps","eq","dt"}|{p+"_"+q for p in "anpt" for q in ("max","sec","exp","rank","flags","mask")}
if __name__=="__main__":
    main(*sys.argv[1:],trace_schema=TRACE|EXTRA)
