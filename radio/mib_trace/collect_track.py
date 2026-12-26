"""Aggregate-only paired MIB tracking capture, reusing the established reset plan."""
import sys
from collect_probe import main
TRACK=set("k cap frame age_ms elapsed peak_start raw_stage norm_stage raw_refs norm_refs raw_pred norm_pred try crc valid confirmed error".split())
if __name__=="__main__":
    main(*sys.argv[1:],trace_schema=TRACK)
