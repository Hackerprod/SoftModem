"""One predeclared midpoint control with identical serial reset procedure."""
from pathlib import Path
import sys,json
import collect_driftpb as prior

if __name__=='__main__':
    prior.collector.PLAN=[(0,'AB')]
    prior.collector.reset=prior.reset
    fields=(prior.TRACE-{'delta_mhz'})|{'half_mhz','high'}
    prior.collector.main(*sys.argv[1:],trace_schema=fields)
    Path(sys.argv[3]).with_suffix('.hold.json').write_text(json.dumps(prior.holds))
