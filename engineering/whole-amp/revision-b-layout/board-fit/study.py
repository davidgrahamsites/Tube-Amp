"""Write one local geometry receipt on request. The default command verifies without writing."""
import json,sys
from pathlib import Path
from hashlib import sha256
import horizontal as h
import native as n
import mount,window,orient as a


def tidy(d):
    if isinstance(d,dict): return {k:tidy(v)for k,v in d.items()}
    if isinstance(d,(tuple,list)):return list(map(tidy,d))
    if isinstance(d,float):return round(d,7)or 0.
    return d


def review():
    signed=n.boards()
    trial=n.proposed(signed)
    config=n.read(n.TRIAL)
    frame=n.read(n.SHELL)
    tray=h.plane(signed,config,frame)
    choices=window.alternatives(signed,config,frame)
    current=window.placements(signed,config,frame,a.TRIALS[-1])
    centered=window.placements(trial,config,frame,a.PREFERRED)
    raised=window.placements(trial,config,frame,a.TRIALS[-1])
    docs=n.SOURCES+[n.D/(f+'.py')for f in ('native','orient','horizontal','mount','window','study','draw')]
    return tidy(dict(units='mm',release=False,hardware_verified=False,operation_authorized=False,
           files={str(f.relative_to(n.W.parent)):n.sha(f)for f in docs},
           native={k:dict(hash=q['hash'],footprints=q['footprints'],mounts=q['mounts'])for k,q in
             {**signed,'proposed':trial['reverb']}.items()},tray=tray,
           columns=h.columns(tray['boards'],signed),vents=h.caps(signed,config,frame),
           signed_poses=choices,signed_shift7=current,plug_trial=centered,plug_raised=raised['window'],
           support=mount.study(trial,config,frame,a.PREFERRED,centered['plugs'])))


def products(q):
    import draw
    return {'review.json':json.dumps(q,indent=1,ensure_ascii=False)+'\n',
            'tray.svg':draw.plan(q),'side.svg':draw.elevation(q)}


def check(q,write=False):
    for key,s in products(q).items():
        file=n.D/key
        if write:file.write_text(s)
        if s!=file.read_text():raise ValueError('Stale evidence '+key)
        print(key,len(s),'characters',sha256(s.encode()).hexdigest()[:16])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without optimization.')
    if sys.argv[1:]not in ([],['--write']):raise ValueError('Use --write only to replace this receipt.')
    check(review(),bool(sys.argv[1:]))
