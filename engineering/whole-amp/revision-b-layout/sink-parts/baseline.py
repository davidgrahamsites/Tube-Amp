"""Read the saved +35 mA B1 model. Never solve a circuit or modify source geometry."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
L=HERE.parent
W=L.parent
C=L/'cooling'
sys.path.insert(0,str(C))
from archive import Loads
from network import Ports,NAMES,TABS
assert Path(sys.modules['network'].__file__).resolve()==C/'network.py'

STUDY=C/'evidence/step35.json'
TABLE=STUDY.with_suffix('.csv')
FILES={'trial':C/'conditions.json','ports':L/'evidence/sink-ports.json',
       'device':L/'evidence/regulator-heat.json','fit':L/'evidence/fit.json',
       'carrier':L/'evidence/carrier-35.json','chassis':W/'three-board-layout/chassis.json'}
RULE=W.parents[1]/'brain/records/DEC-023-china-sourcing.md'
GROUPS=W/'revision-b/evidence/one-china-groups.csv'
INPUT=HERE/'parts.json'


def read(path):return json.loads(path.read_bytes())


def digest(path):return sha256(path.read_bytes()).hexdigest()


def refs(paths):
    return {str(p.relative_to(W.parents[1])):digest(p)for p in sorted(paths)}


def csv_rows(path):
    with path.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))


class Source:
    def __init__(self):
        self.spec=read(INPUT)
        self.study=study=read(STUDY)
        self.data=data={k:read(p)for k,p in FILES.items()}
        paths=[C/'network.py',C/'archive.py',L/'heat/sink_ports.py',GROUPS,*FILES.values()]
        for p in paths:assert digest(p)==study['inputs'][str(p.relative_to(W))],p
        self.sources=[*paths,STUDY,TABLE,INPUT,RULE]
        for v in [study,self.spec,data['ports'],data['fit'],data['carrier'],data['device'],data['trial']]:
            assert not v['hardware_verified'] and not v['release']
        assert not data['fit']['clearance_certified']
        assert data['fit']['settings']['sink_assignment']=={'SK624':['U4'],'SK426':['U5','U6','U7']}
        assert data['trial']==study['trial']
        assert data['carrier']['increment_mA']==35
        assert not self.spec['sourcing']['approved']
        group,=[r for r in csv_rows(GROUPS)if r['group']=='Thermal parts']
        assert group['approval']=='0'
        self.history=h=study['by_increment_mA']['35']
        assert digest(TABLE)==h['csv_sha256']
        table=csv_rows(TABLE)
        self.rows=rows=data['carrier']['rows']
        assert len(table)==len(rows)==464 and len({r['digest']for r in rows})==336
        for i,(x,y) in enumerate(zip(rows,table,strict=True)):
            assert i==x['index']==int(y['index']) and x['tap']==int(y['tap'])
            assert float(y['line_V'])==x['line_V'] and int(y['increment_mA'])==35
            assert abs(x['upper_W']['U6']-float(y['direct_U6_W']))<1.e-8
        def nodes(prefix):return np.array([[float(x[prefix+'_'+k+'_C'])for k in NAMES]for x in table])
        loads=Loads(nodes('restricted_full'),*(np.array([r[k] for r in rows])for k in
                    ('index','tap','line_V','increment_mA')),np.ones(len(rows),bool))
        self.board=Ports(data,loads)
        self.watts=np.array([[r['upper_W'][t] for t in TABS]for r in rows])
        self.groups=np.column_stack((self.watts[:,0],self.watts[:,1:].sum(axis=1)))
        self.add=data['trial']['contact_addition_K_W']
        self.targets=data['trial']['pairs_K_W']
        self.fit=study['physical']
        self.verify={}
        for tag in ['primary','lower_coupling']:
            t,e=self.board.compare(self.targets[tag],self.add)
            error=float(abs(t-nodes(tag+'_0.2')).max())
            assert error<1.e-7
            self.verify[tag]=dict(max_reference_error_K=error,node_residual_W=e['node_residual_W'])

    def tabs(self,pair,addition):
        a,b,m=pair
        bases=self.board.air+self.groups@np.array([[a,m],[m,b]])
        return bases[:,[0,1,1,1]]+self.watts*(self.board.nominal+addition)

    def summarize(self,junctions):
        report={}
        for tap in (120,220):
            mask=self.board.loads.mask(tap=tap)
            tests=junctions[mask]
            i,j=np.unravel_index(np.argmax(tests),tests.shape)
            row=int(np.flatnonzero(mask)[i])
            failed=tests>self.board.goal
            report[str(tap)]=dict(n=len(tests),hot=TABS[j],peak_C=float(tests[i,j]),index=row,
                line_V=self.rows[row]['line_V'],over=int(failed.any(axis=1).sum()),
                failed_by_part=dict(zip(TABS,failed.sum(axis=0).tolist(),strict=True)),
                row_C=dict(zip(TABS,tests[i].tolist(),strict=True)))
        return report
