"""Collect numeric PBCH statistics only, never arbitrary device strings."""
import sys
from collect_center import TRACE, main

FIELDS = TRACE | set("base_mhz measured_mhz cp0 cp1 q0 q1 cpok fstd deg degf port internal".split())
FIELDS |= {f"{name}{i}" for i in range(4) for name in "abegrf"}

if __name__ == "__main__":
    main(*sys.argv[1:], trace_schema=FIELDS)
