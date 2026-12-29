"""Read named desk evidence and verify source links without loading a simulator."""
import ast
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import loss

D = Path(__file__).resolve().parent
R = D.parent
W = R.parent
SIG = R/'signal'
POWER = W/'revision-b-layout/evidence'
PARTS = W.parent/'component-selection/current-build/return-bridge-sample-parts.json'
LIBRARY = Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/Inductor_SMD.pretty')
PATTERN = LIBRARY/'L_Wuerth_HCI-1050.kicad_mod'
E = R/'evidence'


def digest(f):
    return sha256(f.read_bytes()).hexdigest()


def read(f):
    return json.loads(f.read_text())


def literals(f, keys):
    return {n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(f.read_text()).body
            if isinstance(n, ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in keys}


def pairing(records):
    pairs = [(v["BS"], v["output"]) for v in records]
    # Both TI schematics show bootstrap and switched output pins with matching polarity.
    return sorted(pairs) == [(20,21), (24,23), (26,27), (30,29)]


def carrier_checks(data):
    d = data["amplifier"]
    pins = d['bootstrap']
    assert pairing(pins)
    crossed = [dict(p, output={21:23,23:21}.get(p["output"], p["output"])) for p in pins]
    assert not pairing(crossed) and not pairing(pins[:3]) and not pairing(pins+[pins[0]])
    assert {(a["BS"],a["C_evm"],a["C_ds"]) for a in pins} == {
            (26,"C15","C40"), (30,"C16","C43"), (24,"C17","C119"), (20,"C18","C111")}
    mode = d["right_off"]
    assert mode == dict(MODSEL_high=1, ground_pairs=[4,5], signal_pair=[10,11],
                        left_output_pins=[23,21], bootstraps_nF=220)
    assert d['resistance_test']['min_mohm'] is None and d['resistance_test']['max_mohm'] is None
    proposal = read(PARTS)
    assert proposal["order_now_pcs"] == 0 and not proposal["hardware_verified"]
    values = {k["part"]:k["use"] for k in proposal["rows"]}
    assert values[d["part"]] == 1 and values["XAL7030-103MEC"] == 2
    assert values["GRM21BR71H224KA01L"] == len(pins) and values["GRM31MR71H684KA88L"] == 2
    with (POWER/'b1-positions.csv').open(encoding='utf-8-sig') as f:
        b1 = list(csv.DictReader(f))
    assert len(b1) == 444 and not any(v['mpn'] in (d['part'],'XAL7030-103MEC') for v in b1)
    return dict(reviewed_pairs=len(pins), negative_controls=3, assigned_B1_positions=0, native_carrier_checked=False)


def land_check(data):
    source = PATTERN.read_text()
    w, h, gap = next(a['pad_mm'] for a in data['chokes'] if a['part']=='7443251000')
    matches = re.findall(r'\(pad "([12])" smd roundrect\s+\(at ([-.0-9]+) 0\)\s+\(size ([.0-9]+) ([.0-9]+)\)',source)
    assert [k[0]for k in matches]==['1','2']
    for num,x,a,b in matches:
        loss.close(float(x), (w+gap)*(-.5 if num=='1' else .5))
        loss.close(float(a), w)
        loss.close(float(b), h)
    assert '744325016.pdf' in source
    return dict(filename=PATTERN.name, sha256=digest(PATTERN), pad_count=len(matches),
                center_mm=w+gap, across_mm=2*w+gap, other_library_part='744325016', physical_fit=False)


def catalog(data):
    quotes = read(D/'evidence/catalog.json')
    assert quotes['module_sha256']==digest(R/'kit/mainland.py')
    assert not any(quotes[k]for k in ('payment_confirmed','delivery_confirmed','quote'))
    old = E/'one-parts.csv'
    with old.open(encoding='utf-8-sig') as f:
        items = {r["mpn"]:r for r in csv.DictReader(f)}
    results = {}
    for v in data['chokes']+data['lower']['chokes']+[data['amplifier']]:
        part = v['part']
        sample, = [z for z in quotes['observations'] if z['query']==part]
        assert sample['http']=='200' and sample['retrieved_utc'][:10]==data["as_of"]
        assert len(sample['sha256']) == 64 and sample['bytes'] > 0
        if v["code"] is None:
            assert not sample["offers"]
            results[part] = dict(catalog_match=False)
            continue
        offer, = sample["offers"]
        assert offer["mpn"]==part and offer["code"]==v["code"]
        assert offer["url"].startswith('https://item.szlcsc.com/') and offer["unit"]=="个"
        qty = 1 if part==data['amplifier']['part'] else 2
        if part in ('XAL7030-103MEC',data['amplifier']['part']):
            assert items[part]['code']==offer['code'] and int(items[part]['fit'])==qty
        step = v.get('step',1)
        assert offer['minimum_sales']==v.get('minimum',1)
        assert offer['step']==offer['conversion']==step and offer['stock']>=0
        assert not offer['guide'] and not offer['promotion']
        qty = max(step,qty)
        if offer['gd'] is None or offer['gd'] < qty or qty > 5:
            qty = None
        price = None
        if offer['retail_price_visible'] and qty:
            tier, = [k for k in offer["tiers"] if k["startPurchasedNumber"]<=qty<=k["endPurchasedNumber"]]
            assert tier['productPrice']==tier['thePrice'] and not tier['isPriceLess']
            price = tier["thePrice"]
        results[part] = dict(catalog_match=True, code=offer['code'], url=offer['url'],
                         Guangdong_pcs=offer['gd'], minimum_field=offer['minimum_sales'], step=step, trial_pcs=qty,
                         unit_CNY=price, items_CNY=round(qty*price,2) if price is not None else None)
    assert len(results)==len(data['chokes'])+len(data['lower']['chokes'])+1
    assert {s['query'] for s in quotes['observations']}-set(results)=={'744325680','744325820'}
    return results


def validated():
    data = read(D/'parts.json')
    data['lower'] = read(D/'lower.json')
    pilot = read(E/'carrier-load.json')
    other = read(E/'choke-check.json')
    prior = read(W/'simulation/return-mode-current.json')
    assert other["pairs"][0]["before"]["record"]==pilot["record"]
    assert not (other["release"] or pilot["release"] or pilot["hardware_verified"] or other["hardware_verified"])
    files = [D/'parts.json', D/'lower.json', D/'evidence/catalog.json', PARTS, POWER/'b1-positions.csv', E/'one-parts.csv',
             POWER/'carrier-supply.json', R/'kit/mainland.py', SIG/'output_lc.py', E/'choke-check.json',
             D/'review.py', D/'loss.py', D/'inventory.py']
    known = {**pilot["inputs"], **pilot["meter"], **other["inputs"]}
    for name,expected in known.items():
        source = (SIG if name.endswith('.py') else W/'simulation' if name=='return-mode-current.json' else E) / name
        assert digest(source)==expected, name
        files.append(source)
    inputs = {str(f.relative_to(W.parent)):digest(f)for f in files}
    cfg = data['model']
    assert prior['source_pdf_sha256']==data['amplifier']['mode_sha256']
    assert {d["extra_U6_A"]for d in read(E/'aux-limits.json')['profiles'].values()}=={pilot['available_A']}
    lc = cfg['LC']
    args = pilot["request"]
    assert [args[k] for k in ('hz','pf','low','high','rise','steps','edge')] == [20000,1000,.7,166.9,60,1200,0]
    assert [q['case'] for q in other['pairs']] == [f'1000-0.7-{n}-20000-1200' for n in (0,1)]
    for pair, trial in zip(other['pairs'], [args, dict(args, edge=1, high=164.1, rise=0)], strict=True):
        for phase in ('before', 'after'):
            row = pair[phase]
            assert row['request'] == trial
            lo, hi = row['limits_V']
            assert (round(lo,3), round(hi,3)) == (124.670,134.042)
            v = row['record']['peak_V']
            loss.close(min(v - lo, hi - v),row['record']['margin_V'])
    assert literals(SIG/'output_lc.py',{'PARTS'})['PARTS']==(1.e-5,1.e-5,680.e-9,680.e-9)
    assert lc["nominal_uH"] == 10 and lc["nominal_nF"] == 680
    for k in ("inductor","capacitor"):
        assert lc[k+"_fraction"]==pilot["request"]["allowance"][k]
    meter = literals(SIG/'carrier_meter.py', {'CHOKE','SWITCH','K'})
    close = loss.close
    close(meter['SWITCH']*1000, data['amplifier']['resistance_test']['typ_mohm'])
    close(meter['CHOKE']*1000, data['chokes'][0]['dcr_mohm']['model_top'])
    close(meter['K'], cfg['alpha_per_K'])
    assert {q["rail_V"]for q in pilot["scenarios"]}==set(cfg["rail_V"])
    assert {int(k) for k in read(POWER/'carrier-supply.json')['totals']}==set(cfg['increment_trials_mA'])
    assert len(pilot["scenarios"])==12
    for z in pilot['scenarios']:
        key = "right_on_mA" if z["right_enabled"] else "right_off_mA"
        lo,hi = (prior["tables"]["BD"]["published_by_V"][v][key]for v in ("12","18"))
        close(1000*z["pvcc_A"], lo+(hi-lo)*(z["rail_V"]-12)/6)
        close(z["analog_and_protection_A"], prior["separate_analog_trial_A"]+prior["protection_trial_A"])
    return data, pilot, other, inputs
