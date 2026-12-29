"""Carry the revised U4 and U5 drops into the two independently powered inhibit paths."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json
import re
import subprocess
import sys
import math

import u4_trace as trace
import check_u4_independent_shutdown as old
import check_u4_bus_start as bus
import check_u4_foldback as fold
import check_u4_uv_latch as uv
import check_u4_pulse_memory as memory

E=trace.E
SOURCES=[Path(__file__),Path(old.__file__),Path(bus.__file__),Path(fold.__file__),
         Path(uv.__file__),Path(memory.__file__),Path(old.__file__).with_name('u4-uv-supervisor.cir'),
         E/'power-packages.json',E/'pin-capacitance.json',E/'feeds.json',old.DIODE,old.TI_MODEL,old.VENDOR/'LT3086.sub']
EXTRA=dict(max_bus_V='MAX V(bus)',max_shdn_V='MAX V(enable)',peak_R242_A='MAX I(Rshdn)',
           max_before_feed_A='MAX I(Rfeed) FROM=.150 TO=.179',
           peak_before_safe_A='MAX I(Vs2m) FROM=.150 TO=.179',
           short_bus_max_V='MAX V(bus) FROM=.181 TO=.187',
           source_before_V='MIN V(head) FROM=.150 TO=.179',
           min_bus_late_V='MIN V(bus) FROM=.460 TO=.549',
           latchA_peak='MAX V(mlat)',latchB_peak='MAX V(latchB)',
           t_final='MAX time')


def inputs():
    hashes={p.name:trace.hashfile(p) for p in SOURCES}
    assert [hashes[x.name] for x in SOURCES[-3:]]==[old.DIODE_SHA,old.TI_SHA,old.MODEL_HASHES['LT3086.sub']]
    loaded=lambda n:json.loads((E/(n+'.json')).read_text())
    q=loaded('power-packages')
    parts={r['ref']:r for r in q['parts']}
    assert {r['ref'] for r in parts.values() if 'U4_SET' in r['pins'].values()}=={'U4','R240'}
    assert {r['ref'] for r in parts.values() if r['ref'].startswith('C') and '+12V' in r['pins'].values()}=={
        'C203','C204','C223','C243','C245','C247'}
    assert parts['C223']['value']==parts['C203']['value']=='100n'
    assert parts['C240']['pins']=={'1':'U4_COMP','2':'GND'}
    assert parts['JC034']['pins']=={'1':'U4_ENABLE','2':'+12V','3':'GND'}
    selection=loaded('feeds')['further']['snapshots'][15]
    cap=loaded('pin-capacitance')
    assert selection['pair']=='3.00 screened' and selection['U5']=='8.2 screened'
    return hashes,selection,cap


def build(rail,mode,which,sel,cap,step=10):
    j=old.CASES[which]
    # Leave the archived deck generator intact. Generate a fresh circuit for each fault.
    d,names=old.make_deck((rail,*j))
    history=trace.stamp(d)
    high=mode=='spread'
    lo,hi=cap['U4_output_uF']
    bulk=110 if high else 80
    local=(hi-110-.2) if high else (lo-80.)
    small=.2 if high else .08
    input_uF=35. if high else 15.
    pair=sel['installed_U4_ohm'][int(high)]
    u5pair=sel['installed_U5_ohm'][int(high)]
    start=sel['peak_U5_A']
    enable=11220. if high else 10780.
    edits={
        'Rfeed head src 8.066500339999997':f'Rfeed head src {pair}',
        'Cloc src 0 10u Rser=.005':f'C241 src 0 {input_uF-.33}u Rser=.005',
        'Cset res set 12n':'* No parallel SET capacitor on the issued trial. Keep C240 in compensation.',
        'Cout res 0 20u Rser=.003':f'Cout res 0 {local}u Rser=.003',
        'C203 bus 0 .1u Rser=.02':f'C203 bus 0 {small}u Rser=.02\nC223 bus 0 {small}u Rser=.02',
        'C204 bus 0 120u Rser=.06':f'C204 bus 0 {bulk}u Rser=.06',
        'R804 bus u5in 19.1':f'Rbreak bus cutoff .25\nCcoilguard cutoff 0 1u Rser=.020\nR804 cutoff u5in {u5pair}',
        'B5load u5in 0 I=.159523*':f'B5load u5in 0 I={start}*',
        'Rshdn head enable 11000':f'Rshdn head enable {enable}',
        '.tran 0 .55 0 10u':f'.tran 0 .55 0 {step}u',
    }
    for a,b in edits.items():
        assert d.count(a)==1,a
        d=d.replace(a,b)
    assert d.count('12n')==1 and 'Ccomp lag 0 12n' in d and 'Cset ' not in d
    assert '.save V(bus) V(u5in)' in d
    d=d[:d.rindex('.end')] + '.save I(Rshdn)\n'
    d+=''.join(f'.meas tran {k} {v}\n' for k,v in EXTRA.items())+'.end\n'
    code=dict(rail=rail,mode=mode,step_us=step,index=which,stimulus=j,archived=history,applied=trace.stamp(d),
        input_uF=input_uF,C204_uF=bulk,local_out_uF=local,direct_output_uF=bulk+local+2*small,
        R242=enable,feed_ohm=pair,five_feed_ohm=u5pair,load_5_input_A=start)
    return d,list(names)+list(EXTRA),code


def solve(folder,deck,fields,info):
    path=folder/('inhibit-'+info['applied']+'.json')
    if path.exists():return json.loads(path.read_text())
    with TemporaryDirectory(prefix='u4-inhibit-') as work:
        f=Path(work)/'inhibit.cir'
        f.write_text(deck)
        task=subprocess.run([trace.EXE,'-b',str(f)],capture_output=True,timeout=900)
        log=f.with_suffix('.log').read_bytes().decode('utf-16le')
        if task.returncode or re.search('fatal error|timestep too small|simulation failed',log,re.I):
            raise RuntimeError(log[-820:])
        result={}
        for name in fields:
            m=re.search(rf'^{name}:.*?=\s*([-+.\deE]+)',log,re.M|re.I)
            if not m or not math.isfinite(float(m[1])):raise ValueError((name,log[-570:]))
            result[name]=float(m[1])
    assert abs(result['t_final']-.55)<1.e-7
    q=dict(info,measure=result)
    path.write_text(json.dumps(q,allow_nan=False))
    return q


def run(folder,test=False):
    known,sel,cap=inputs()
    # At the low edge, take the largest two series drops. At the high edge test the largest fault current.
    cases=[(16.,'spread',0),(27.,'compact',1)]
    cases.extend((v,s,i) for i in (2,1,0,3,5,6,7,8,4,9) for v,s in ((16.,'spread'),(27.,'compact')))
    rows=[]
    for key in dict.fromkeys(cases):
        d,names,r=build(*key,sel,cap)
        q=solve(folder,d,names,r)
        rows.append(q)
        x=q['measure']
        print(*key,r['stimulus'][-1],x['bus_before_V'],x['u5_before_V'],x['latchA'],x['latchB'],x['bus_end'],x['max_bus_recovery_V'],flush=True)
        if test:return
    assert len(rows)==20
    doc=dict(hardware_verified=False,release=False,hashes=known,rows=rows,
        scope='Loaded bus at 27 C. Keep the 0.1 ohm and 0.5 uH loop, explicit ground-current adjustment, TL431 models, two behavioral TPS3762D02 channels and the prior behavioral TPS26630 timers. The 5 V branch has a constant 0.25 ohm on-state and an imposed load versus input voltage. No actual logic startup, pass-element temperature limit, coil waveform or mechanical action. Test separate concrete wire, timing and capacitor faults. Not a complete single-fault matrix.')
    (E/'u4-inhibit.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),len(sys.argv)>2)
