"""Check the local T05 selections, acquisition, mode and part limits before arithmetic."""
import ast
from math import isclose
from pathlib import Path
from sample import D, R, S, W, SIM, SCREEN, LEGACY, TARGET, FREQ, ORDERS, read, digest
from network import TURNS, LMAG

PARTS = R/'return-parts'
BRIDGE = W.parent/'component-selection/current-build/return-bridge-sample-parts.json'


def close(x,y):
    if not isclose(x,y,abs_tol=2.e-11,rel_tol=1.e-10):
        raise ValueError((x,y))


def literal(path,key):
    return next(ast.literal_eval(n.value) for n in ast.parse(path.read_text()).body
                if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id==key)


def check_parts():
    original = read(PARTS/'parts.json')
    trial, = [p for p in read(PARTS/'lower.json')['chokes'] if p['part']=='744325650']
    assert trial['L_uH']==6.5 and trial['dcr_mohm']=={
            'reference_C':20,'typical':12.5,'minimum':11.25,'maximum':13.75,'tolerance_fraction':.1}
    assert trial['drop_A']=={'10':4.4,'30':10} and trial['rise_A']=={'50':8.4}
    assert original['chokes'][0]['dcr_mohm']['model_top']==69.5
    assert original['model']['alpha_per_K']==.00393 and original['amplifier']['right_off']['ground_pairs']==[4,5]
    assert original['amplifier']['resistance_test']=={
         'typ_mohm':90,'min_mohm':None,'max_mohm':None,'PVCC_V':21,'output_A':.5,'T_J_C':25}
    cap, = [p for p in read(BRIDGE)['rows'] if p['part']=='GRM31MR71H684KA88L']
    assert cap['use']==2 and cap['alternate_url']=='https://item.szlcsc.com/983940.html'
    assert read(SIM/'return-mode-current.json')['tables']['BD']['estimated_at_15V_mA']=={
        'right_on_mA':31.5,'right_off_mA':19.}
    old = read(SIM/'mable-filter-trial.json')['winding']
    close(old['ratio'],TURNS)
    close(old['assumed_low_H'],LMAG)


def selected(screen):
    fit = S/'leg_fit.py'
    table = literal(fit,'TABLE')
    assert literal(S/'leg_trial.py','TRIAL')=='744325650' and literal(fit,'FIXED')==(5760.,5000.)
    rejected = screen['rejected_fit']
    assert len(rejected)==2 and rejected[0]['margin_V']>0>rejected[1]['margin_V']
    assert all((x['request']['Cf_pF'],x['request']['Cg_pF'])==(1196,781) for x in rejected)
    assert not screen['release'] and not screen['hardware_verified']
    rows = screen['cases']
    assert len(rows)==len({v['case'] for v in rows})==18
    keys = {(r['request']['pf'],r['request']['low'],r['request']['side']) for r in rows}
    assert keys=={(p,r,i) for p in (0,500,1000) for r in (.5,.6,.7) for i in (0,1)}
    values = screen['values']
    assert (values['passed'],values['failed'])==(18,0)
    for row in rows:
        q = row['request']
        side = q['side']
        assert (q['part'],q['hz'],q['steps'])==('744325650',20000,1200)
        assert q['Cf_pF']==1200 and q['Cg_pF']==table[q['pf']][q['low']]
        assert (q['allowance']['inductor'],q['allowance']['capacitor'])==(.002,.001)
        assert q['switch_ohm']==(.09 if side else .135)
        close(q['L_uH'],6.5*(1+.002*(2*side-1)))
        close(q['C_nF'],680*(1+.001*(2*side-1)))
        assert q['rise_K']==(0 if side else 60) and q['high']==(164.1 if side else 166.9)
        close(q['choke_ohm'],(.01125 if side else .01375)*(1+.00393*(5+q['rise_K'])))
        a = row['fit']['winding']
        close(a['Rlowcopper'],q['low']*(1+.00393*q['rise_K']))
        close(a['Rhighcopper'],q['high']*(1+.00393*q['rise_K']))
        assert row['margin_V'] > 0 and [v['cycle'] for v in row['cycles']]==[17,18]
        for c in row['cycles']:
            for name,letter in (('positive','P'),('negative','N')):
                for key in ('switch','choke'):
                    close(c['losses_W'][key+'_'+letter], c['rms_A'][name]**2*q[key+'_ohm'])
    return rows


def inputs():
    screen = read(SCREEN)
    receiver = read(TARGET)
    historical = read(LEGACY)
    check_parts()
    cases = selected(screen)
    files = [SCREEN, TARGET, LEGACY, BRIDGE, PARTS/'parts.json', PARTS/'lower.json',
             SIM/'mable-filter-trial.json', SIM/'mable-parallel-108-rating.json',
             W/'tools/check_return_common_carrier.py', W/'tools/spice_runtime.py', *sorted(D.glob('*.py'))]
    known = {**screen['inputs'],**screen['generator'],**screen['values']['budget']['inputs'],
             **historical['source_sha256']}
    for name,expected in known.items():
        path, = [root/name for root in (R/'evidence',S,W/'tools',SIM) if (root/name).is_file()
                 and digest(root/name)==expected]
        files.append(path)
    assert not receiver['release'] and not receiver['hardware_verified'] and not historical['hardware_verified']
    assert digest(D/'sample.py')==receiver['adapter_sha256']
    assert digest(W/'tools/spice_runtime.py')==receiver['runtime_sha256']
    assert read(SIM/'mable-parallel-108-rating.json')['vendor_model_sha256']==receiver['models']
    points={q['hz']:q for q in receiver['samples']}
    assert len(points)==len(receiver['samples'])==15 and len(receiver['checks'])==2
    assert set(points)=={k*f for f in FREQ for k in ORDERS}
    assert all(p['admittance_S'][0]>0 for p in points.values())
    files = {str(x.relative_to(W.parent)):digest(x) for x in files}
    return screen,cases,receiver['checks'],points,historical['rows'],files
