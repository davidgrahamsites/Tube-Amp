"""Compare the archived supply with 464 solved loads at an additional 30 mA."""
import argparse
import csv
from hashlib import sha256
import io
import json

import full_heat
import full_input
import full_parts
from archive import HERE
from network import NAMES

REPORT = HERE/'evidence/full.json'
CASES = HERE/'evidence/full.csv'


def pack(rows, health, heat, caps, diode):
    """One row per electrical condition. Keep duplicate origins and the original indices."""
    file = io.StringIO()
    for i,r in enumerate(rows):
        part = health[i]
        record = {k:r[k] for k in ('index','source_index','tap','line_V','mode','increment_mA','U6_out_A')}
        for key in ('min_positive_V','max_positive_V','min_negative_V','max_negative_V','rms_A',
                    'U6_margin_V','direct_U6_W','positive_minus_projection_V','U6_minus_projection_W'):
            record[key] = part[key]
        for name in ('target_full','restricted_full','primary_0.2','lower_coupling_0.2'):
            for j,ref in enumerate(NAMES):
                record[name+'_'+ref+'_C'] = float(heat[name][i,j])
        record['ESR_ohm'] = r['meter']['esr_ohm']
        for ref in full_parts.CAPS:
            for key in ('rms_A','esr_W','leakage_W','total_W','raw_span_V'):
                record[ref+'_'+key] = caps[ref][i][key]
        for j,d in enumerate(full_input.direct.DIODE):
            record[d+'_forward_W'] = float(diode[i,j])
        if i==0:
            writer = csv.DictWriter(file,fieldnames=list(record),lineterminator='\n')
            writer.writeheader()
        writer.writerow({k:(format(v,'.11g') if isinstance(v,float) else v) for k,v in record.items()})
    return file.getvalue().encode()


def electrical(u,f,projected,matched):
    check = {}
    values = ('min_positive_V','min_negative_V','max_positive_V','max_negative_V',
              'U6_margin_V','rms_A','direct_U6_W')
    for tap in (120,220):
        ids = [i for i,r in enumerate(f['rows']) if r['tap']==tap]
        extras = [r for r in u['direct']['rows'] if r['tap']==tap and r['increment_mA']==30]
        check[str(tap)] = {}
        for name in ('baseline','projection','pilot','full'):
            data = []
            for i in ids:
                q = u['limits']['rows'][i]
                if name=='baseline':
                    data.append([i,*q['positive_V'][:1],q['negative_magnitude_V'][0],q['positive_V'][1],
                              q['negative_magnitude_V'][1],q['headroom_V']['U6'],
                              u['rectifier']['rows'][i]['winding_rms_A'],q['upper_W']['U6']])
                elif name=='projection':
                    data.append([i]+[projected[i][key] for key in
                                      ('pmin_V','nmin_V','pmax_V','nmax_V','U6_margin_V','rms_A','U6_W')])
                elif name=='full' or i in {r['index'] for r in extras}:
                    data.append([i]+[matched[i][k] for k in values])
            entries = {}
            for j,key in enumerate(values,1):
                take = min if key.startswith('min') or key=='U6_margin_V' else max
                selected = take(data,key=lambda x:x[j])
                entries[key] = dict(value=selected[j],index=selected[0])
            check[str(tap)][name] = dict(n=len(data),**entries)
    return check


def carrier(u):
    initial = u['carrier']['available_A']
    chosen = [r for r in u['carrier']['scenarios'] if r['rail_V']==14.5 and r['unmodeled_W']==.2]
    assert len(chosen)==2 and {r['right_enabled'] for r in chosen}=={True,False}
    return {str(inc):dict(budget_mA=(initial*1000+inc),
                          by_right_enabled={str(r['right_enabled']):dict(demand_mA=r['peak']['A']*1000,
                                 margin_mA=(initial-r['peak']['A'])*1000+inc) for r in chosen})
            for inc in (0,25,30,35)}


def calculate():
    old,u,f,bridge,inputs = full_input.obtain()
    deck_count = full_input.check_decks(f,old)
    expected,measurements,summary = full_input.replay(u,f,old)
    thermal,table = full_heat.thermal(old,u,f,expected,measurements)
    pilot = full_heat.pilot(old,u)
    caps,cs = full_parts.ripple(u,f)
    tabs,ds = full_parts.diode_tabs(u,f,bridge)
    csv_content = pack(f['rows'],measurements,table,cs,ds)
    output = dict(hardware_verified=False,release=False,inputs=inputs,conditions=old['trial'],
             extra_mA=30,rows=len(measurements),distinct_decks=deck_count,
             scope='Steady-state model comparisons. Keep the diode forward-power response separate. Hold layout and hardware decisions.',
             full_csv_sha256=sha256(csv_content).hexdigest(),
             direct=summary,electric=electrical(u,f,expected,measurements),heat=thermal,
             pilot=pilot,initial_carrier_sensitivity=carrier(u),ripple=caps,diodes=tabs)
    return output,csv_content


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true',help='Read and verify the saved products.')
    args = parser.parse_args()
    out,rows = calculate()
    data = (json.dumps(out,allow_nan=False,indent=1,sort_keys=True)+'\n').encode()
    for path,content in ((CASES,rows),(REPORT,data)):
        if args.verify:
            if content != path.read_bytes():
                raise SystemExit('Check the current inputs for '+path.name)
        else:
            path.write_bytes(content)
        print('full.py','verified' if args.verify else 'wrote',path.name,sha256(content).hexdigest())
    print('cases',out['rows'],'decks',out['distinct_decks'],'minimum V',out['direct']['min_positive_V'])
    for name,r in out['heat']['reconciliation'].items():
        print(name,r['device'],'lumped',round(r['lumped_C'],5),'board',round(r['board_C'],5))


if __name__=='__main__':
    run()
