"""Build warm inputs in a temporary folder. Recheck recorded circuits without transient solves."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import shutil

import warm_identity as binding
import warm_net as warm
import pin_review as pins
import load_decision as driver
import rating_source as rated
import guard_burst as burst
import grid_paths
import bleed_verify
from rating_windows import E,read,sha,LINES,files

PRIVATE={'sic':'unitedsic/UJ3N065080K3S-v3.1.txt','US1G':'diodes/US1G.spice.txt',
    'BAV199':'diodes/BAV199.spice.txt','us1m':'diodes/US1M.spice.txt','tlv':'ti/TLV9152-rev-B.lib'}
OUT=E/'warm-rebuild.json'


def generate(folder,source):
    """Copy private models from an identified local cache. Never distribute their contents."""
    if any(folder.iterdir()):raise ValueError('Use an empty scratch folder')
    for name,rel in PRIVATE.items():
        src=source/rel
        if not src.is_file():raise FileNotFoundError(f'Provide the recorded local model for {name} at {src}')
        shutil.copyfile(src,folder/name)
    warm.vendor_models(folder)
    decks=warm.assemblies(folder)
    assert set(decks)==set(LINES)
    for line,deck in decks.items():
        (folder/f'basis-{line}.cir').write_text(deck)
        (folder/f'warm-{line}.cir').write_text(warm.protected(deck))


def negatives(folder):
    name='warm-220.cir'
    q=folder/name
    digest=read(binding.INDEX)['circuits'][name]['original']
    initial=q.read_bytes()
    model=folder/'tlv'
    part=model.read_bytes()
    cases={'resistor':initial.replace(b'R41 screen_limited EL34_SA 1874',b'R41 screen_limited EL34_SA 1875'),
        'missing include':initial.replace(b'.include "',b'* omitted "',1),'extra include':initial+b'.include "other"\n'}
    def reject(which):
        try:binding.validate(q,which)
        except AssertionError:return 1
        raise AssertionError('An altered circuit passed')
    count=0
    try:
        count+=reject('0'*64)
        for data in cases.values():
            assert data!=initial
            q.write_bytes(data)
            count+=reject(digest)
        q.write_bytes(initial)
        model.write_bytes(part+b'\n* alternate test file\n')
        count+=reject(digest)
    finally:
        q.write_bytes(initial)
        model.write_bytes(part)
    binding.validate(q,digest)
    return count


def verify(folder):
    circuit=read(binding.INDEX)['circuits']
    changed=[]
    for name,q in circuit.items():
        binding.validate(folder/name,q['original'])
        if sha(folder/name)!=q['original']:changed.append(name)
    assert len(changed)==14
    count=negatives(folder)
    for old,trial in [(read(E/'socket-paths.json'),grid_paths.run(folder)),
                      (read(E/'bleed-verify.json'),bleed_verify.verify(folder))]:
        for key,expected in old['hashes'].items():
            if key.endswith('.cir'):
                binding.validate(folder/key,expected)
                assert trial['hashes'][key]==sha(folder/key)
                trial['hashes'][key]=expected
        assert json.loads(json.dumps(trial))==old
    known=read(E/'output-source.json')
    files(known['scripts'])
    for line,record in zip(LINES,known['rows'],strict=True):
        d=rated.identify(folder,line)
        assert list(d.pop('cards'))==known['selected_cards']
        assert d==record
    result=pins.records(folder,True)
    assert json.loads(json.dumps(result))==read(E/'grid-faults.json')
    speaker=driver.study(True)
    assert json.loads(json.dumps(speaker))==read(E/'load-decision.json')
    paired=[]
    for line in LINES:
        steps=[]
        for n in (64,128):
            _,_,control=burst.setup(folder,line,n)
            steps.append(control['fixture'])
        assert len(set(steps))==1
        paired.append(dict(line_V=line,circuit=steps[0]))
    watched=[Path(__file__),binding.INDEX,Path(binding.__file__),E/'output-source.json',E/'grid-faults.json',
        E/'load-decision.json',E/'socket-paths.json',E/'bleed-verify.json',Path(bleed_verify.__file__),Path(grid_paths.__file__)]
    return dict(release=False,hardware_verified=False,operation_authorized=False,layout_updated=False,
        regenerated=len(changed),negative_controls=count,grid_records=len(result['records']),
        load_records=len(speaker['rows']),lines_V=list(LINES),burst_identities=paired,
        hashes={p.name:sha(p) for p in watched},scope='Rebuilt from a temporary KiCad schematic XML export and the five private models. Verified included files by content. No transient simulation, circuit release or physical test.')


def main():
    if not __debug__:raise RuntimeError('Run with Python assertions enabled')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--models',type=Path,default=Path.home()/'.cache'/'renegade')
    modes=ap.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check',action='store_true')
    modes.add_argument('--write',action='store_true')
    a=ap.parse_args()
    with TemporaryDirectory() as work:
        folder=Path(work)
        generate(folder,a.models)
        doc=verify(folder)
    text=json.dumps(doc,indent=1,allow_nan=False)+'\n'
    if a.write:OUT.write_text(text)
    assert OUT.read_text()==text
    print('Warm inputs, rejected changes, grid records and speaker points',
          doc['regenerated'],doc['negative_controls'],doc['grid_records'],doc['load_records'])


if __name__=='__main__':main()
