"""Run the paired residual diagnostic with strict fields."""
import sys
from collect_center import main, TRACE

if __name__ == "__main__":
    main(*sys.argv[1:], trace_schema=TRACE | {"base_mhz","measured_mhz"})
