"""Apply the staggered SF0/SF5 grid to the fast tracking experiment only."""
from pathlib import Path
import subprocess
import sys
from prepare_acquisition import edit, here


def instrument(main):
    """Keep logical labels stable and use physical deadlines throughout."""
    edit(main/"pair.inc", [
        ("esp_sdr_dl_set_pci(g.pci);", r"""esp_sdr_dl_set_pci(g.pci);
            /* Direct acquisition can finish after the first grid slot.
             * Project once, before storing the session and initializing clocks. */
            if (experiment && g.count && !fallback) {
                uint64_t boundary=g.origin;
                double period=frame_cycles*(1.0+ppb*1e-9);
                uint64_t now=sdr_cycles64();
                uint64_t steps=now<boundary?0:(uint64_t)floor((now-boundary)/period)+1;
                g.origin=boundary+(uint64_t)llround(steps*period);
                if (g.origin<=now) {
                    steps++;
                    g.origin=boundary+(uint64_t)llround(steps*period);
                }
                printf("GRID boundary=%llu now=%llu steps=%llu origin=%llu\n",
                       (unsigned long long)boundary,(unsigned long long)now,
                       (unsigned long long)steps,(unsigned long long)g.origin);
            }"""),
    ])
    edit(main/"recovery.inc", [
        ("/* Absolute receiver phase", """/* Absolute offsets from the acquisition origin. SF5 adds its half frame
 * only when requesting lead time. The following cycle starts at 5300 ms. */
static int grid_ms(int sec)
{
    static const int offsets[5]={300,1750,2600,4050,5000};
    return ((sec-1)/5)*5000+offsets[(sec-1)%5];
}
static uint64_t grid_request[2], grid_at[2];

/* Absolute receiver phase"""),
        ("(int64_t)sec*1000*ms", "(int64_t)grid_ms(sec)*ms"),
        ("target+(1000-5-20)*ms", "(int64_t)g->origin+(int64_t)(grid_ms(sec+1)-25)*ms"),
        ("(int64_t)at>=target+1000*ms","(int64_t)at>=limit"),
        ("if (sdr_cycles64()>target+750*ms)", """/* Leave a decode interval and serial guard before the next SF0. */
        if (sdr_cycles64()>target+(300-25-60)*ms)"""),
    ])
    edit(main/"adaptive.inc", [
        ("(uint64_t)(1000*sec+950)*ms", "(uint64_t)((diag?grid_ms(sec):1000*sec)+950)*ms"),
        ("        if (diag) diag->attempts++;", """        if (diag) {
            diag->attempts++;
            grid_request[attempt]=request;
            grid_at[attempt]=at;
        }"""),
        ("uint64_t target=g.origin+(uint64_t)sec*1000*ms;",
         "uint64_t target=g.origin+(uint64_t)(recover?grid_ms(sec):1000*sec)*ms;"),
        ("            adapt_probe(s,&g,&clock,at,sec);", r'''            if (recover) {
                grid_request[1]=0;
                grid_at[1]=0;
            }
            adapt_probe(s,&g,&clock,at,sec);
            if (recover) {
                uint64_t end=sdr_cycles64();
                printf("S0_TIME sec=%d target=%llu at=%llu/%llu request=%llu/%llu end=%llu cycles=%lld\n",
                       sec,(unsigned long long)target,(unsigned long long)grid_at[0],
                       (unsigned long long)grid_at[1],(unsigned long long)grid_request[0],
                       (unsigned long long)grid_request[1],(unsigned long long)end,
                       (long long)((int64_t)end-(int64_t)grid_request[0]));
                if (end>g.origin+(uint64_t)(grid_ms(sec+1)-25)*ms)
                    printf("LATE sec=%d reason=s0_overrun\n",sec);
            }'''),
        ("            if (recover) recovery_window(s,g,sec,target,&clock,ppb);",
         r'''            if (recover) {
                recovery_window(s,g,sec,target,&clock,ppb);
                uint64_t end=sdr_cycles64();
                printf("PBCH_TIME sec=%d end=%llu\n",sec,(unsigned long long)end);
                if (end>target+275*ms) printf("LATE sec=%d reason=pbch_overrun\n",sec);
            }'''),
    ])


if __name__=="__main__":
    subprocess.run([sys.executable,str(here/"prepare_recovery_fast.py"),*sys.argv[1:]],check=True)
    instrument(Path(sys.argv[2])/"main")
