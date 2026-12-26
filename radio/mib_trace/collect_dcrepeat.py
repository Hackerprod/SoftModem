"""Single predeclared repeat of the paired DC probe."""
import sys,json
from pathlib import Path
import collect_driftpb as prior
from collect_frontstats import EXTRA
if __name__=='__main__':
    prior.collector.PLAN=[(0,'AB')]
    prior.collector.reset=prior.reset
    prior.collector.main(*sys.argv[1:],trace_schema=prior.TRACE|EXTRA)
    Path(sys.argv[3]).with_suffix('.hold.json').write_text(json.dumps(prior.holds))
