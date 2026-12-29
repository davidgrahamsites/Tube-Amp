"""Solve both return junctions with all three terminals present and retain local heat coefficients."""
from pathlib import Path
from dataclasses import replace
import numpy as np
import json,sys
import legs_dc as root
import ports
from loopviz.geometry import shapes
from adapter import version,sha


def variant(file,mode):
    b=root.prepare(file,mode=='thin')
    if mode!='wide':return b
    cu=[replace(q,thickness_mm=.08 if i in (0,3)else .018)for i,q in enumerate(b.stackup.copper)]
    # Wider copper is an electrical sensitivity only. Do not issue a scaled artwork.
    tracks=[replace(t,width=t.width*1.20,geom=shapes.segment(t.start,t.end,1.20*t.width))
            if t.net.split('/')[-1]in ('LO_P','LO_N','OUTPL','OUTNL') else t for t in b.tracks]
    return replace(b,stackup=replace(b.stackup,copper=cu),tracks=tracks)


def run(file,mode,h):
    b=variant(file,mode)
    assert b.stackup.copper[0].thickness_mm=={'nominal':.07,'thin':.06,'wide':.08}[mode]
    output={}
    tiles={}
    for i,label in enumerate('PN',1):
        src='U2.23' if i==1 else 'U2.21'
        refs=[[src,'L%d.1'%i],['C%d.1'%(16+i),'L%d.2'%i,'J3.%d'%i]]
        groups={}
        for code,group in zip(['driver','junction'],refs):
            net=b.find_pads(*group[0].split('.'))[0].net
            q,table=ports.response(b,net,group,h)
            assert np.linalg.eigvalsh(q['terminal_ohm'])[0]>0
            assert all(not q.layers or 'F.Cu'in q.layers for q in b.pads()if q.net==net)
            groups[code]=q
            tiles[label+'_'+code]=table
        # Hold the capacitor pad as reference. Reduce two port excitations to an equivalent star.
        r=np.array(groups['junction']['terminal_ohm'])
        source=groups['driver']['terminal_ohm'][0][0]
        mid=.5*(r[0,1]+r[1,0])
        star=dict(driver=source,from_choke=r[0,0]-mid,to_cap=mid,to_J3=r[1,1]-mid)
        assert min(star.values())>=-1.e-10
        assert abs(star['from_choke']+star['to_cap']-r[0,0])<1.e-10
        through=source+star['from_choke']+star['to_J3']
        groups.update(star_mohm={k:float(1000*v)for k,v in star.items()},through_mohm=1000*through)
        output[label]=groups
    return output,tiles


def fit(file,cache,verify=False):
    fn='junctions'
    target=cache/(fn+'.json')
    pack=cache/(fn+'.npz')
    native=sha(file)
    rows=[]
    blocks={}
    for h in (.07,.035):
        for mode in ('nominal','thin','wide'):
            result,tiles=run(file,mode,h)
            rows.append(dict(mode=mode,pitch_mm=h,legs=result))
            if h==.035:
                blocks.update({mode+'_'+k:v for k,v in tiles.items()})
            print('junctions.py',h,mode,*[round(sum(leg['star_mohm'][k]for k in ('driver','from_choke')),5)
                for leg in result.values()],'post',round(sum(leg['star_mohm']['to_J3']for leg in result.values()),5),flush=True)
    doc=dict(board=native,solver=version(),reader=sha(Path(__file__)),adapter=sha(Path(ports.__file__)),
        grade='Copper DC at 80 C. Terminals are equipotential. Topology and ratings remain open.',
        step_mm=.5,rows=rows,release=False,hardware_verified=False)
    if verify:
        stored=json.loads(target.read_text())
        assert stored.pop('cells_hash')==sha(pack)
        assert json.loads(json.dumps(doc))==stored
        with np.load(pack)as data:
            assert set(data.files)==set(blocks)
            for k in blocks:np.testing.assert_allclose(data[k],blocks[k],atol=1.e-14,rtol=1.e-9)
    else:
        np.savez_compressed(pack,**blocks)
        doc['cells_hash']=sha(pack)
        target.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':fit(Path(sys.argv[1]),Path(sys.argv[2]),'--check'in sys.argv)
