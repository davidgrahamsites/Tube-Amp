"""Describe frozen board positions outside the order. The position receipt owns membership."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

# The index supplies a functional name and its engineering record. A specific
# decision in the inventory takes precedence over the purchasing explanation.
OPEN_REVIEWS = (
    ('Main', 'C2', 'Clean treble capacitor', 'preamp-small-capacitors.json',
     'The 250 pF axial candidate can be 12 mm long. The frozen holes are 10 mm apart. Choose a supported mounting position.'),
    ('Main', 'C9 C15', 'Drive-channel treble capacitor', '../picofarad-caps/cb466-fit.html#cb502',
     'Try the two 470 pF KEMET samples in the 10 mm holes. Check lead fit and clearance to the adjacent parts.'),
    ('Main', 'C22', 'Phase-splitter capacitor', 'small-tone-cap-offers.json',
     'The 47 pF WIMA sample has 5 mm lead spacing. The frozen holes are 10 mm apart. Use the sample for the next layout.'),
    ('Main', 'R909', 'Effects-return gain adjustment', 'return-gain-fixture-parts.json',
     'Review R909 and its trimmer beside U901. Use the revision B trial and keep the old supplier record separate.'),
    ('Main', 'R910 R911', 'Effects-return feedback resistor', 'return-gain-fixture-parts.json',
     'The return test uses 18.2 kΩ and 20 kΩ surface-mount resistors. The frozen board has radial resistor holes 3.81 mm apart. Decide how the feedback pair and trimmer will mount beside U901.'),
    ('PowerControl', 'C12 C13 C25 C26', 'Tube supply filter capacitor', '../power-film/filter-bank-review.html#buy',
     'The Panasonic parts have only 3.3 to 3.9 mm beside rectifiers. Their maker recommends 10 mm. The low-cost mainland parts need a different lead pattern. Hold the four-piece order until the mount is chosen.'),
    ('PowerControl', 'C29 C30', 'Plate-supply reservoir capacitor', 'parallel-bank-offer.json', ''),
    ('PowerControl', 'C505 R506 R507', 'Preamp heater reference', 'heater-divider-array-parts.json', ''),
    ('PowerControl', 'JC021', 'Auxiliary supply charging connector', 'aux-bank-connector-parts.json',
     'The charging model reaches 84.66 A at switch-on. The connector has a 12 A nominal rating. Test the mated sample under the startup pulse.'),
    ('PowerControl', 'R17', 'Preamp filter feed resistor', 'power-rail-filter-parts.json',
     'The 5 W, 10 kΩ candidates exceed the 15.24 mm hole spacing. The proposed separate mount must handle the capacitor discharge pulse.'),
    ('PowerControl', 'R40', 'Power-tube bias feed resistor', 'power-rail-filter-parts.json',
     'A shorted bias diode can put a 24.4 W peak and 3.52 W sustained load on this 1 kΩ resistor. The checked power resistor exceeds the available space. Use the separate mounting trial.'),
    ('PowerControl', 'R801 R802', '12 V regulator feed resistor', 'u4-feed-resistor-parts.html',
     'The frozen part number identifies the old feed pair. The revised U4 feed uses two 3.3 Ω test resistors. Check switch clearing time, pulse energy and temperature before selecting the installed pair.'),
    ('PowerControl', 'R803 R804', '5 V regulator feed resistor', 'u5-feed-resistor-parts.json',
     'The revised U5 feed uses two 9.1 Ω resistors. A short can put 5.20 W into each. Check the cutoff time, hot rating and lead bends on the separate sample pair.'),
    ('PowerControl', 'U3', '5 V relay reset supervisor', '../../whole-amp/control-switching/results/u3-reset-window.json',
     'The frozen supervisor can hold reset at a healthy 4.75 V. The adjustable replacement needs a carrier and a timing check during supply loss.'),
    ('PowerControl', 'U5 U7', 'Removable supply regulator', 'power-control-semiconductor-parts.json',
     'The regulator lead diagonal can reach 1.1245 mm. The frozen holes are 1.10 mm. Check the removable contacts, tab insulation and heatsink on the samples.'),
    ('Reverb', 'D603 D604', 'Spring-return mute clamp diode', 'wet-clamps.html', ''),
    ('Reverb', 'JR3', 'Spring tank return connector', 'spring-tank-header-parts.json',
     'Try a spare from the JR2 pack beside C604. Nominal clearance is 0.34 mm. Check straight plug insertion and removal with both parts seated.'),
    ('Reverb', 'R605', 'Spring tank drive resistor', 'r605-offer.json',
     'The 2 W, 220 Ω resistor falls short at the hot fault load. The stronger 3 W sample needs its own mount. Its leads can be thicker than the finished holes.'),
)


def board_hold_rows(existing_rows):
    """Return one zero-order row per omitted or open site. Accept only the existing hold rows."""
    report = json.loads((HERE/'three-board-purchase-position-counts.json').read_text())
    with (HERE/'current-parts.csv').open(encoding='utf-8-sig', newline='') as stream:
        native = {(r['board'], r['reference']):r for r in csv.DictReader(stream)
                  if r['present_on'] in ('Board', 'Board and schematic')}
    requested = {}
    for row in existing_rows:
        owner, ref = row['references'].split()
        key = (owner, ref)
        if key in requested or row['stage'] not in ('holds', 'do_not_fit') or str(row['order']) != '0':
            raise ValueError(f'Invalid or repeated hold row for {owner} {ref}')
        requested[key] = row
    reviews = {(owner, ref):(item, source, note) for owner, refs, item, source, note in OPEN_REVIEWS
               for ref in refs.split()}
    rows = []
    for owner, board in report['by_board'].items():
        omit = {r['reference']:r for r in board['excluded_from_Mable_build_by_decision']}
        active = set(board['remaining_open_references'])
        named = {r['reference']:r['mpn'] for r in board['known_mpn_outside_board_order']}
        if active & omit.keys() or len(active)+len(omit) != board['counts']['outside_board_order']:
            raise ValueError(f'Overlapping or missing positions on {owner}')
        for ref in sorted(active | omit.keys()):
            key = (owner, ref)
            position = native[key]
            if position['current_part'] != named.get(ref, ''):
                raise ValueError(f'Manufacturer number differs from the position report for {owner} {ref}')
            status = position['status'].removeprefix('Hold: ')
            stage = 'do_not_fit' if ref in omit else 'holds'
            if ref in omit:
                item, source, notes = 'Retired circuit position', omit[ref]['source'], omit[ref]['reason']
                if position['current_part'] or notes != status:
                    raise ValueError(f'Omit decision differs from frozen register for {owner} {ref}')
            else:
                item, source, explanation = reviews[key]
                specifics = status if position['status'].startswith(('Hold: ', 'Sample only: ')) else ''
                notes = explanation or specifics
            old = requested.pop(key, None)
            if old is not None:
                # These specific decisions came through the reviewed purchase
                # register. A conflict requires a review of that source.
                if (old['stage'] != stage or old.get('part','') != position['current_part']
                        or old.get('notes') not in (notes,status) or str(old.get('use','')) not in ('','0')):
                    raise ValueError(f'Purchase decision differs from the position register for {owner} {ref}')
                notes = old['notes']
            if not notes or not (HERE/source.split('#')[0]).is_file():
                raise ValueError(f'Missing reason or engineering record for {owner} {ref}')
            rows.append(dict(stage=stage,item=item,part=position['current_part'],supplier_code='',
                             references=f'{owner} {ref}',use=0 if ref in omit else '',order=0,
                             supplier='Design record', url=source,alternate_url='',notes=notes))
    if requested:
        raise ValueError(f'Prior hold rows are absent from the frozen position report: {sorted(requested)}')
    totals = report['physical_board_totals']
    if (len(rows) != totals['outside_board_order']
            or sum(r['stage']=='holds' for r in rows) != totals['remaining_open']
            or sum(r['stage']=='do_not_fit' for r in rows) != totals['omitted_from_current_build']):
        raise ValueError('Published dispositions do not reconcile with the board count')
    return rows
