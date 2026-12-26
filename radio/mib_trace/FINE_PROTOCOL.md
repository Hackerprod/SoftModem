# Receiver lead crossover

Public SI reception only. Keep the same acquisition, RF, checks, 240 MHz
clock and 40 ms grid. Eight resets order 23232323 for fixed coarse arm
A/B. Fine lead pattern 8,20,20,8,20,8,8,20 us repeated twelve times
per reset, complement on resets 3,4,5,6. Check realized timing, estimated
SFN classes, observed RV on assignments, CP lock and both edge margins.
Compute CP absolute as round(offset*15.36/240)+cp residual for processed
rows only. Conservative full-subframe range 0..364 for 16380 raw samples.

Each reset contributes 48 scheduled slots per lead, whether or not captured.
Require >=5/8 strict wins, >=10 percentage points advantage in accepted
messages, valid records, no control hits. No change of lead in production
from this exploratory series alone. Report actual intervals including the
commanded lead changes and compensated grid time. Check continuity per
reset with the same criteria as PHASE_PROTOCOL.md (96 captures and 95
two-step intervals, nonempty 8-slot blocks and <=8 consecutive misses).
No substitutions. Mark mixed-lead runs separately from confirmation.
