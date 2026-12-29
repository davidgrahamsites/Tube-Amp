"""All recorded cases. The main gate driver remains high unless a case explicitly opens it."""
import json,sys
import guard_trial as g
from sense_meter import run

def jobs():
    for law in ('fet',1,3):
        for corner in (0,31):
            for od in (0.,.020):
                yield 'voltage',dict(law=law,corner=corner,od=od)
        for event in ('hot_loss','primary','logic','command_loss','command_return'):
            yield 'loss',dict(law=law,event=event,initial=267,bleed_open=True,drive_open=event=='primary',ms=.9)
        for old in (True,False):
            yield 'supervisor',dict(law=law,event='guard',initial=267,bleed_open=True,old=old,ms=.9,short_ch=True)
        for start in (0,285.424):
            yield 'current',dict(law=law,initial=start,oc=True,ms=.7)
    for event in ('boot','boot_block','boot_absent','boot_slow'):
        yield 'start',dict(event=event,corner=0,od=0,weak=True,oc=True,limit=2.,ms=2.)
    for tag,extra in [('no_return',dict(event='command_return',watch=False,ms=3.,initial=240)),
                       ('short_gap',dict(event='transient_loss',initial=267,ms=.8)),
                       ('forced_refresh',dict(event='pulse_forced')),
                       ('missing_pickup',dict(pickup_open=True)),
                       ('open_shunt',dict(stuck_open=True)),
                       ('slow_command',dict(logic_us=550)),
                       ('sustained',dict(logic_us=150)),
                       ('open_shunt_current',dict(stuck_open=True,oc=True,initial=0,ms=.6)),
                       ('lost_pickup_current',dict(pickup_open=True,oc=True,initial=0,ms=.6))]:
        yield 'challenge',dict(law=1,**extra,label=tag)
    for law in ('fet',1):
        yield 'cap',dict(law=law,cap_u=90,ms=7.5)
    for p in [dict(law=1),dict(law='fet'),dict(law=1,initial=0,oc=True,ms=.7),
              dict(law=1,event='guard',initial=267,bleed_open=True,old=False,ms=.9,short_ch=True)]:
        yield 'refine',dict(p,ns=25)
def batch(lane):
    rows=[]
    for i,(group,p)in enumerate(jobs()):
        if i%2!=lane:continue
        try:r=run(p)
        except AssertionError as ex:
            if 'timestep too small' not in str(ex).lower():raise
            r=dict(case=p,stop=str(ex).split('stderr doAnalyses: TRAN: ')[-1].split("', 'stderr tran")[0].strip())
        rows.append(dict(index=i,group=group,**r))
        print(i,group,*(round(r[k],4) if r.get(k)is not None else '-' for k in ('rail_peak_V','fault_to_off_us','sense_to_off_us','gate_end_V')),r.get('stop',''),flush=True)
    (g.E/f'runs-{lane}.json').write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
if __name__=='__main__':batch(int(sys.argv[1]))
