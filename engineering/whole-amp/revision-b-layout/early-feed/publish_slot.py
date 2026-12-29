"""Publish the tolerance trial only after a native refill and an independent pin comparison."""
from pathlib import Path
from unittest.mock import patch
import sys
import disk,identity,trials
import publish_early as src
from publish_early import prior,p,BASE,HOLD
E=src.E/'slot'
DEST=p.L/'slot-review'
DOC=src.DOC.replace('early-feed/evidence/','early-feed/evidence/slot/').replace(
    'Keep the two 1.30 mm slots clear.', 'Check both 1.30 mm slots. Check the In1 and In6 copper cutouts at H1 and H4.')


def pins(root,cli,check):
    with disk.drawing(),patch.object(trials,'E',E):
        doc=identity.run(cli,root)
        doc['method']=p.sha(Path(identity.__file__))
        assert (doc['tracks'],doc['vias'])==(1051,78)
        trials.issue('identity',doc,check)
        assert doc['candidate']!=p.read(src.E/'identity.json')['candidate']
        print('publish_slot.py',doc['faults_detected'],'test errors detected',doc['candidate'],flush=True)


def run(root,cli,check):
    assert p.verify()==BASE['candidate']
    before=p.read(src.E/'project.json')
    assert prior.content(src.DEST)==before['candidate']
    pins(root,cli,check)
    with (disk.drawing(),patch.object(trials,'E',E),
          patch.multiple(src,E=E,DEST=DEST,DOC=DOC,dependencies=disk.factory)):
        if check:
            doc=p.read(E/'project.json')['staging']
        else:
            doc=src.accepted(root)
            assert set(doc['candidate'])==set(before['candidate'])
            assert [k for k,v in doc['candidate'].items()if before['candidate'][k]!=v]==[str(p.BOARD)]
            if not DEST.exists():src.install(root,doc['candidate'])
        assert prior.content(DEST)==doc['candidate']and doc['factory']['code']==disk.factory()
        checks,paths=prior.inspect(DEST,doc['candidate'],dict(erc_drc=BASE['checks']))
        assert paths==[s.replace('/discharge-review/','/slot-review/') for s in BASE['libraries']]
        assert p.verify()==BASE['candidate']
        result=dict(parent=p.sha(p.RECORD),identity=p.sha(E/'identity.json'),method=p.sha(Path(__file__)),
            factory=p.sha(Path(src.__file__)),checks=checks,libraries=paths,staging=doc,board_hash=doc['board_hash'],
            candidate=doc['candidate'],kicad=BASE['kicad'],main_changed=False,reverb_changed=False,**HOLD)
        trials.issue('project',result,check)
    assert prior.content(src.DEST)==before['candidate']
    print('publish_slot.py',len(result['candidate']),result['board_hash'],checks,flush=True)


if __name__=='__main__':
    assert __debug__
    check=sys.argv[1]=='--check'
    run(DEST if check else Path(sys.argv[1]),sys.argv[2],check)
