"""Rebuild an isolated board and verify it. Save only reports with --record."""
from datetime import datetime,timezone
import argparse,json
from staging import HERE,stage,run_drc,guard,digest,META,PCB,read
import separate,fit

DEST=HERE/'evidence'


def write(name,d): (DEST/name).write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')


def test():
    room=fit.check()
    with stage()as (out,record,external):
        separate.apply(out)
        pre=digest(out/PCB)
        code,drc=run_drc(out)
        print('trial.py · KiCad exit',code,flush=True)
        for k in ('violations','unconnected_items','schematic_parity'):
            print(k,len(drc[k]))
            for q in drc[k][:6]:print(q['description'],[s['description']for s in q.get('items',[])])
        if code:raise SystemExit(code)
        import audit
        result=audit.measure(out,separate.GROUPS)
        final=digest(out/PCB)
        assert all(digest(out/name)==h for name,h in record['candidate'].items()if name!=str(PCB))
    assert not out.exists()and guard()==record
    checks=dict(source_hash=record['board_hash'],source_manifest=digest(META),native_count=len(record['candidate']),
        external_libraries=external,temporary_removed=True,source_unchanged=True,
        prefill_hash=pre,refilled_hash=final,kicad=record['kicad'],exit_code=code,
        kicad_options=['--all-track-errors','--schematic-parity','--severity-all','--refill-zones','--save-board','--exit-code-violations'],
        release=False,hardware_verified=False,operation_authorized=False,
        factory={f:digest(HERE/f)for f in ['staging.py','overlay.py','separate.py','fit.py','audit.py','fault.py','trial.py']},
        geometry=room,copper=result)
    print('Refilled SHA256',final,flush=True)
    print('Segments',result['identity']['tracks'],'Barrels',result['barrels'])
    print('Overlap changes',result['projection']['changes'])
    return checks,drc


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--record',action='store_true')
    options=cli.parse_args()
    checks,drc=test()
    if options.record:
        write('drc.json',drc)
        write('checks.json',checks)
    else:
        assert read(DEST/'checks.json')==json.loads(json.dumps(checks))
        old=read(DEST/'drc.json')
        assert all(drc[k]==old[k]for k in ('violations','unconnected_items','schematic_parity','ignored_checks'))
