"""Match a regenerated tube deck to its recorded raw bytes and three included model contents."""
from pathlib import Path
from hashlib import sha256
import json
import re
import sys
from rating_windows import E,read,sha,LINES,files

HERE=Path(__file__).resolve()
INDEX=E/'warm-inputs.json'
VENDOR=E.parents[1]/'simulation'/'mable-parallel-108-rating.json'
INCLUDES=('dm12ax7s.inc','OPAx134.LIB','tlv')


def fingerprint(raw):
    """Read the three included models. Only the path text may differ between two work folders."""
    from warm_net import fixture_hash
    names=re.findall(r'(?m)^\.include "([^"\n]+)"$',raw)
    assert tuple(Path(n).name for n in names)==INCLUDES
    assert len(re.findall(r'(?im)^\s*\.include\b',raw))==3
    included={Path(n).name:sha(n) for n in names}
    assert included['tlv']==read(VENDOR)['vendor_model_sha256']['TLV9152']
    return dict(deck=fixture_hash(raw),included=included)


def validate(path,published):
    """Require the original recorded digest and the exact content-normalized circuit."""
    index=read(INDEX)
    assert not index['hardware_verified'] and not index['release']
    files(index['hashes'])
    r=index['circuits'][path.name]
    actual=sha(path)
    if published not in (r['original'],actual):raise AssertionError(path.name+' original identity')
    if fingerprint(path.read_text())!=r['identity']:raise AssertionError(path.name+' circuit changed')


def register(folder):
    import warm_net as w
    w.vendor_models(folder)
    controls=read(E/'socket-paths.json')
    assert len(controls['cuts'])==19
    seen={}
    for file in sorted(E.glob('pin-*.json')):
        for k,v in read(file).get('hashes',{}).items():
            if k.endswith('.cir'):seen.setdefault(k,set()).add(v)
    circuits={}
    for v in LINES:
        base=folder/f'basis-{v}.cir'
        warm=folder/f'warm-{v}.cir'
        assert w.protected(base.read_text())==warm.read_text()
        assert controls['hashes'][warm.name]==sha(warm)
        for f in (base,warm):
            digest=sha(f)
            assert seen[f.name]=={digest},f.name
            circuits[f.name]=dict(original=digest,identity=fingerprint(f.read_text()))
    paths=[HERE,Path(w.__file__),VENDOR,E/'socket-paths.json']
    return dict(release=False,hardware_verified=False,circuits=circuits,
       hashes={p.name:sha(p) for p in paths},vendor=read(VENDOR)['vendor_model_sha256'],
       scope='The original .cir digests include absolute paths. Preserve them. For a new path, check the rest of the deck and all three external model files by content. No private models are stored here.')


if __name__=='__main__':
    assert len(sys.argv)==3 and sys.argv[2] in ('--bind','--check')
    folder=Path(sys.argv[1])
    if sys.argv[2]=='--bind':
        data=register(folder)
        raw=json.dumps(data,indent=1,allow_nan=False)+'\n'
        if not INDEX.exists():INDEX.write_text(raw)
        assert INDEX.read_text()==raw
    for key,r in read(INDEX)['circuits'].items():
        validate(folder/key,r['original'])
    print('Verified',len(read(INDEX)['circuits']),'warm and basis circuits.')
