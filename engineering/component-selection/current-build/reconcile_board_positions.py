"""Refresh the purchase counts in the frozen-board evidence record, preserving its wire and mechanical survey."""
import csv
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BOARDS = ROOT/'engineering/whole-amp/three-board-layout/boards'
sys.path.insert(0, str(ROOT/'engineering/whole-amp/tools'))
from native_sexpr import children, fps, parse

RECEIPT = HERE/'three-board-purchase-position-counts.json'


def read_csv(name):
    with (HERE/name).open(newline='', encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))


def omitted_parts(decisions, purchases):
    """Identify retired circuits by their design decisions, independent of missing part numbers."""
    name = 'power-control-passive-parts.json'
    passive = json.loads((HERE/name).read_text())
    old_driver = passive['historical_contact_circuit']
    refs = old_driver['references'] + old_driver['unreleased_related_ICs']
    sources = {('PowerControl',ref): name for ref in refs}
    sources.update({('Main',ref): name for ref in passive['related_main_reservoirs']['references']})
    sources['PowerControl','R35'] = 'power-rail-filter-parts.json'

    # Retired purchased parts retain an explicit zero line even when the frozen
    # footprint and the original manufacturer field still exist.
    zero = {(r['references'],r['review']) for r in purchases if r['retail_status']=='Do not fit'}
    recorded = {key:d for key,d in decisions.items() if d['status'].startswith('Do not fit:')}
    assert ('Reverb','R609') in recorded
    assert {(key[1],d['status']) for key,d in recorded.items()} == zero
    assert len(recorded)==len(zero)
    assert all(int(r['circuit_quantity'])==0 and not r['current_part'] for r in purchases
               if r['retail_status']=='Do not fit')
    for key, d in recorded.items():
        sources[key] = d['source']
    for key, source in sources.items():
        assert decisions[key]['source'] == source and not decisions[key]['current_part'], key
    return sources


def count_board(name, inventory, ordered, omissions, decisions):
    native_root = parse((BOARDS/f'Renegade_{name}.kicad_pcb').read_text())
    native = fps(native_root)
    assert len(native) == len(children(native_root,'footprint')) and native.keys() == inventory.keys(), name
    holes, lands, reserved, sites = set(), set(), set(), set()
    for ref, fp in native.items():
        package = fp[1].strip('"')
        assert inventory[ref]['footprint'] == package, (name,ref)
        if package.startswith('MountingHole:'):
            holes.add(ref)
        elif package == 'Renegade_Whole:WirePad_1.3mm':
            lands.add(ref)
        elif any('dnp' in a for a in children(fp,'attr')):
            reserved.add(ref)
        else:
            sites.add(ref)
    selected = {r for r in sites if (r,inventory[r]['current_part']) in ordered}
    outside = sites-selected
    omitted = {ref for board,ref in omissions if board == name}
    assert omitted <= outside
    remaining = outside-omitted
    known = {r for r in outside if inventory[r]['current_part']}
    no_mpn = outside-known
    assert omitted <= no_mpn
    decisions_out = []
    for ref in sorted(omitted):
        key = (name,ref)
        d = decisions[key]
        assert inventory[ref]['status'] == d['status'] and inventory[ref]['board_value'] == d['expected'][2], key
        decisions_out.append({'reference':ref, 'reason':d['status'], 'source':omissions[key]})
    counts = dict(native_footprints=len(native),physical_component_sites=len(sites),
                  listed_in_board_order=len(selected),mounting_holes=len(holes),wire_lands=len(lands),
                  without_current_mpn=len(no_mpn),outside_board_order=len(outside),
                  reserved_DNP=len(reserved),known_mpn_outside_board_order=len(known),
                  omitted_from_current_build=len(omitted),remaining_open=len(remaining),
                  remaining_open_with_current_mpn=len(remaining & known),
                  remaining_open_without_current_mpn=len(remaining-known))
    assert len(native) == len(holes)+len(lands)+len(reserved)+len(sites)
    assert len(sites) == len(selected)+len(omitted)+len(remaining)
    return dict(counts=counts, without_current_mpn=sorted(no_mpn),
                known_mpn_outside_board_order=[{'reference':r,'mpn':inventory[r]['current_part']} for r in sorted(known)],
                mounting_holes=sorted(holes),reserved_DNP=sorted(reserved),
                excluded_from_Mable_build_by_decision=decisions_out,remaining_open_references=sorted(remaining))


def main():
    report = json.loads(RECEIPT.read_text())
    inventory = read_csv('current-parts.csv')
    purchases = read_csv('current-purchase.csv')
    decisions = {(x['board'],x['reference']):x for x in json.loads((HERE/'current-decisions.json').read_text())['exceptions']}
    omitted = omitted_parts(decisions, purchases)
    ordered = {(ref,r['current_part']) for r in purchases if r['current_part'] for ref in r['references'].split(';')}
    # The current shopping register prints bare references. Require one physical
    # board or socket owner per ordered reference plus manufacturer number.
    owners = Counter((r['reference'],r['current_part']) for r in inventory
                     if r['present_on'] in ('Board','Board and schematic','Chassis wiring plan'))
    assert all(owners[key]==1 for key in ordered)
    for name in report['by_board']:
        rows = [r for r in inventory if r['board']==name and r['present_on'] in ('Board','Board and schematic')]
        native_rows = {r['reference']:r for r in rows}
        assert len(rows)==len(native_rows)
        report['by_board'][name] = count_board(name,native_rows,ordered,omitted,decisions)
    totals = sum((Counter(b['counts']) for b in report['by_board'].values()),Counter())
    assert totals['physical_component_sites']==249 and totals['native_footprints']==326
    assert totals['listed_in_board_order'] + sum(r['present_on']=='Chassis wiring plan' and
                (r['reference'],r['current_part']) in ordered for r in inventory)==len(ordered)
    assert totals['outside_board_order']==totals['omitted_from_current_build']+totals['remaining_open']
    assert totals['remaining_open']==totals['remaining_open_with_current_mpn']+totals['remaining_open_without_current_mpn']
    report['physical_board_totals'] = dict(totals)
    # Preserve the native and wire-survey hashes that define this frozen set.
    source_hashes = report['source_sha256']
    mutable = [HERE/n for n in ('current-parts.csv','current-purchase.csv','current-decisions.json')]
    cited = [HERE/source.split('#')[0] for source in set(omitted.values())]
    cited.extend(HERE / decisions[key]['decision_evidence'] for key in omitted
                 if decisions[key].get('decision_evidence'))
    for path in [*mutable,*cited]:
        relative = str(path.resolve().relative_to(ROOT))
        source_hashes[relative] = sha256(path.read_bytes()).hexdigest()
    for relative,digest in source_hashes.items():
        assert sha256((ROOT/relative).read_bytes()).hexdigest()==digest, relative
    report['reconciliation'] = {
        'factory':Path(__file__).name, 'unit':'One unique reference on one frozen board.',
        'identity':'Physical sites = listed in board order + explicitly omitted from current build + remaining open. Outside board order = explicitly omitted + remaining open.',
        'JR4':'The frozen connector carries wet audio. Its fitted and order quantities are zero. The three-wire DC control has a separate bench connection.',
        'R609':'The frozen Reverb board still has the original 1 MΩ resistor footprint. The expression-control decision removes its audio wiper connection. The current purchase register records zero R609. R617 and R618 keep their independent 1 MΩ jobs.',
        'other_zero_quantity_sites':'D209 is marked DNP on the native board and already sits outside the 249 component sites. Heater-reference and supply carrier trials retain open installation decisions on their frozen sites.'}
    RECEIPT.write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n')
    print(dict(totals))


if __name__ == '__main__':
    main()
