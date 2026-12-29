"""One offline run. Do not apply these outputs to the active design."""
import sys
import drive,edges,interlock,interruption,positions,power,records,startup

def results():
    old=records.checksums()
    base=records.read('budget')['available_A']
    assert abs(base-.059600421156996736)<1e-12
    data=records.read('limits')
    md=records.read('mode')['tables']['BD']['published_by_V']
    summary=power.compare(records.rows('basis'),records.rows('former'),md,base)
    truth,traces=interlock.audit()
    parts,groups=positions.catalog(sum((records.read(name)['rows']for name in
                                     ('offers','logic_offers','catalog')),[]))
    results=dict(hardware_verified=False,operation_authorized=False,release=False,order=False,
        quote=False,source_sha256=old,load=summary[1],inventory=groups,edges=edges.result(),
        old_144k=drive.led(set_r=144000,out_r=267),new=drive.led(),wide=drive.led(.01),
        failed=drive.led(.02,100,70),losses=drive.heat(),control=power.losses(data['budget']['VP_items']),
        VA=drive.va(data['power']['amplifier']['worst']),RAW=interruption.detector(),
        capture=interruption.capture(),VP=interruption.window(data['power']['bridge']['start_V']),
        startup=startup.study(),reset={k:v for k,v in traces.items()if k!='traces'})
    assert old==records.checksums()
    return {'results.json':results,'feed-control.csv':summary[0],'parts.csv':parts,
          'gate-cases.csv':truth,'timing.json':traces['traces']}

if __name__=='__main__':
    if sys.argv[1:]not in (['--write'],['--check']):raise SystemExit('Supply --write or --check')
    out=results()
    records.save(out,sys.argv[1]=='--check')
    a=out['results.json']
    print(sys.argv[1],len(out),'records',a['load']['points'],'load comparisons',
          len(out['gate-cases.csv']),'gate rows',a['reset']['cases'],'timing cases',
          a['inventory']['positions'],'test-section positions')
