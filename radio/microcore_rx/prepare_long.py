"""Extend the adaptive host with one bounded in-memory session on the RX worker."""
from pathlib import Path
import subprocess
import sys

here=Path(__file__).resolve().parent
subprocess.run([sys.executable,str(here/'prepare_adapt.py'),*sys.argv[1:]],check=True)
main=Path(sys.argv[2])/'main'
(main/'session.inc').write_bytes((here/'session.inc').read_bytes())

def change(name, rules):
    """Require a unique source match for every integration point."""
    p=main/name
    s=p.read_text()
    for old,new in rules:
        if s.count(old)!=1:
            raise ValueError(old)
        s=s.replace(old,new)
    p.write_text(s)

change('adaptive.inc',[
    ('#include "adapt_gate.h"','#include "adapt_gate.h"\n#include "session.inc"'),
    ('at=next_at(at+frame_cycles,frame_cycles);\n            if (at<sdr_cycles64()+4*ms) at+=frame_cycles;',
     'at=lead_time(at+frame_cycles,g->origin,clock,0);'),
    ('for (int sec=1;sec<=70;sec++) {','''int segment=delay_ms_rx<=-7 ? -delay_ms_rx-6 : 0;
    if (segment>1) { clock=session.clock; last=session.last; }
    int stop=segment?segment*60:70;
    for (int sec=segment?stop-59:1;sec<=stop;sec++) {'''),
    ('uint64_t at=next_at(target,frame_cycles);\n        if (at<sdr_cycles64()+4*ms) at+=frame_cycles;',
     'uint64_t at=lead_time(target,g.origin,&clock,ppb);'),
    ('at=next_at(target,frame_cycles);\n            if (at<sdr_cycles64()+4*ms) at+=frame_cycles;',
     'at=lead_time(target,g.origin,&clock,ppb);'),
    ('if (prior!=clock.last_seconds) last=sec;', 'if (prior!=clock.last_seconds) last=sec;\n            if (segment) {session.clock=clock;session.last=last;}')
])
change('pair.inc',[
    ('if (delay_ms_rx<=-5) adapt_windows', '''if (delay_ms_rx==-7) {
                session.g=g; session.khz=khz; session.rounds=rounds; session.seed=ppb;
                session.saved=saved; session.residual=g.sum-corr*1e-6f*khz;
                adapt_init(&session.clock,ppb);
                session.expected=2;
            }
            if (delay_ms_rx<=-5) adapt_windows'''),
    ('        esp_sdr_dl_set_cfo(0);','''        if (session.expected) {
            session.expires=esp_timer_get_time()+15000000LL;
            if (s.errors) finish_session();
            printf("END errors=%d stack=%u\\n",s.errors,(unsigned)uxTaskGetStackHighWaterMark(NULL));
            return s.errors?s.last_error:0;
        }
        esp_sdr_dl_set_cfo(0);''')
])
change('bridge.c',[
    ('if (xQueueReceive(g_requests, &g_request, portMAX_DELAY) != pdTRUE) continue;', '''TickType_t wait=portMAX_DELAY;
        if (session.expected) {
            int64_t left=session.expires-esp_timer_get_time();
            if (left<=0) {finish_session();continue;}
            wait=pdMS_TO_TICKS((left+999)/1000);
        }
        if (xQueueReceive(g_requests,&g_request,wait)!=pdTRUE) {finish_session();continue;}'''),
    ('if (!rc && (delay_ms_rx <= -3 && delay_ms_rx >= -6)) rc = drift_pair', '''if (session.expected && (delay_ms_rx>=-7 || esp_timer_get_time()>=session.expires))
            rc=finish_session();
        if (!rc && delay_ms_rx<=-8) {
            int part=-delay_ms_rx-6;
            if (part!=session.expected || session.khz!=g_request.khz ||
                session.rounds!=g_request.rounds || session.seed!=g_request.ppb) {
                finish_session(); rc=-EINVAL;
            } else {
                struct stats s={0};
                adapt_windows(&s,session.g,session.residual,session.seed);
                if (part==3 || s.errors) rc=finish_session();
                else { session.expected++; session.expires=esp_timer_get_time()+15000000LL; }
                if (s.errors) rc=s.last_error;
                printf("END errors=%d stack=%u\\n",s.errors,(unsigned)uxTaskGetStackHighWaterMark(NULL));
            }
        }
        else if (!rc && (delay_ms_rx <= -3 && delay_ms_rx >= -7)) rc = drift_pair'''),
    ('void microcore_rx_init(void)', '''int sm_long_v1(int khz,int rounds,int ppb,int part)
{
    if (part<1 || part>3 || ppb < -30000 || ppb > 30000) return -EINVAL;
    return submit(khz,rounds,1,-6-part,ppb);
}
void microcore_rx_init(void)'''),
    ('    adapt_deadline=esp_timer_get_time()+110000000LL;', ''),
    ('    g_request.khz = khz;', '    if (delay<=-5) adapt_deadline=esp_timer_get_time()+110000000LL;\n    g_request.khz = khz;'),
    ('ESP_ELFSYM_EXPORT(sm_adapt_v1),','ESP_ELFSYM_EXPORT(sm_adapt_v1),\n        ESP_ELFSYM_EXPORT(sm_long_v1),')
])
