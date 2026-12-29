"""Replay one unbroken circuit from an unpowered T1 through the loaded startup."""
import joint_trial as j
from joint_trial import loaded, E, a, settings, json, sys, patch, bounds
import verify_loaded as ref
from importlib.util import spec_from_file_location,module_from_spec

def gather(partial=False):
    rows=[]
    for i in range(20):
        if partial and not j.path(i).exists():continue
        row=json.loads(j.path(i).read_bytes())
        case,spec=loaded.SPEC[i]
        margin=j.check(i,row)
        q=row['continuous']
        assert settings(i)==(q['cycle'],q['index']) and type(q['offset'])is int
        assert q['offset']>=3000 and .03345<q['time_s']<=.0335+1.e-12
        assert 0<q['J']<.015 and 0<q['max_V']<50
        volts=bounds(q)
        assert volts['normal'] and volts['possible']
        peak=row['result']['max_A']
        old=json.loads(loaded.path(i).read_bytes())
        rows.append(dict(index=i,line_V=spec[0],name=case,cycle=q['cycle'],pretest=q['pretest_margin_V'],
            current_mA=volts['margin_mA'],energy_J=q['J'],post_A=q['post_current_A'],peak_A=peak,
            change_mA=1000*(peak-old['result']['max_A']),margin_mV=margin))
    return rows

def replay():
    rows=gather()
    assert len(rows)==20
    source=spec_from_file_location('time_review',E.parent.parent/'verify.py')
    gate=module_from_spec(source)
    source.loader.exec_module(gate)
    assert a is gate.act
    original=a.check_hash
    def check(key,i,row):
        assert key=='fixed'
        with j.joined(i),loaded.loaded():
            return original(key,i,row)
    def choose(key,i):
        assert key=='fixed'
        return j.path(i)
    with patch.object(a,'path',choose),patch.object(a,'check_hash',check),patch.object(loaded,'path',j.path):
        report=gate.full()
        extra=ref.mixed(report)
    assert report['limits']['V']['value']>.12
    assert sorted({r['line_V']for r in rows})==[108,132,198,242]
    return dict(cases=rows,startup=report,mixed=extra,additional_V=.12,
                reserve_V=report['limits']['V']['value']-.12,
                peak_A=max(r['peak_A']for r in rows),
                worst_mV=min(r['margin_mV']for r in rows),
                pretest_V=min(r['pretest']for r in rows),
                pretest_mA=min(r['current_mA']for r in rows),
                change_mA=max(rows,key=lambda r:abs(r['change_mA']))['change_mA'],
                max_energy_J=max(r['energy_J']for r in rows),
                max_port_A=max(r['post_A']for r in rows),
                marks=len(rows)*70,automatic_interlock=False,hardware=False,release=False)

if __name__=='__main__':
    assert __debug__
    if sys.argv[1:]==['--partial']:
        v=gather(True)
        print('Verified',len(v),[q['index']for q in v])
        if v:print(v[-1])
    else:
        out=replay()
        text=json.dumps(out,indent=1,sort_keys=True,allow_nan=False)+'\n'
        target=E/'joint-review.json'
        if sys.argv[1:]==['--save']:target.write_text(text)
        assert target.read_text()==text
        print({k:v for k,v in out.items()if k not in ('cases','startup')})
