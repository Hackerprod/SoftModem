"""Run two passive public-broadcast sessions without retaining sample data."""
import sys
import collect_center as driver
from collect_driftpb import TRACE

EXTRA=set('fpow_milli frail fpeak fdc_ppm fnc_ppm fiq_ppm ftone_ppm fus'.split())
if __name__=='__main__':
    driver.PLAN=[(0,'AB'),(0,'AB')]
    driver.main(*sys.argv[1:],trace_schema=TRACE|EXTRA)
