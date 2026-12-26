"""Select only aggregate scores for the paired factorial control."""
from collect_probe import TRACE,main
from collect_sss import EXTRA
import sys
CROSS=EXTRA|{"dcfo"}|{p+"_"+q for p in "ubcde" for q in ("max","sec","exp","rank","flags","mask")}|{p+"_rival" for p in "anptubcde"}
if __name__=="__main__":
    main(*sys.argv[1:],trace_schema=TRACE|CROSS)
