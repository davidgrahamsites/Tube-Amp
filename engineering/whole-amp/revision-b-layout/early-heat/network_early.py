"""Measure all changed copper except the full ground plane. Never reuse a changed net's old response."""
from pathlib import Path
import json,sys
import numpy as np
from early_heat import HERE,L,E,CAN,BASE,PARENT,NATIVE,read,sha,manifest,check,save
sys.path[:0]=[str(L/'spread/factory'),str(L/'mating/factory'),str(L/'current')]
from spread_transfer import digest,foil_row,update
from adapter import finish,load_board,version
from ports import response,CIRCUITS
from foil import analyze
ORIGINAL=('B_PRE','B_EARLY','HREF')
ADDED=tuple('/04    Screen and preamp filters/EARLY_'+k for k in 'AB')
KEYS=(*ORIGINAL,*ADDED)
ENDS={'B_PRE':'R550.1','B_EARLY':'R552.2'}
SERIES={ADDED[0]:['R550.2','R551.1'],ADDED[1]:['R551.2','R552.1']}
RACK=CAN/'evidence/wide-branches.json'
EXT=L/'evidence/power-branches.json'


def stamp():
    files=[HERE/'network_early.py',RACK,EXT,BASE/'branch-changes.json',BASE/'power-foil.json',BASE/'power-ports.json',
        L/'mating/factory/mesh.py',L/'spread/factory/spread_transfer.py',
        *[L/'current'/(x+'.py') for x in ('adapter','branches','ports','foil','dissipation')]]
    return dict(**manifest(*files),revision=version())


def match():
    signed=read(RACK)
    pcb=load_board(NATIVE)
    assert not pcb.stackup.defaults_used and not pcb.warnings and len(pcb.edge.interiors)==2
    assert [q.thickness_mm for q in pcb.stackup.copper]==[.07]+[.035]*6+[.07]
    assert signed['pcb_hash']==sha(PARENT)and signed['revision']==version()
    prior=signed['copper']
    copper=digest(pcb)
    delta=sorted(k for k in prior if copper.get(k)!=prior[k])
    assert set(delta)=={'GND',*ORIGINAL} and len(prior)==115,delta
    assert set(copper)-set(prior)==set(ADDED)and len(copper)==117
    assert set(k for k in copper if copper[k]==prior.get(k))==set(prior)-set(delta)
    return pcb,copper


def labels(net,group):
    if net in SERIES:return SERIES[net]
    pins=CIRCUITS['power'][net].split()
    assert pins==[group['anchor'],*group['sinks']]
    return pins+([ENDS[net]]if net in ENDS else [])


def basis(pcb,thin):
    # Repeat the 0.1 A allocation probes on both high rails. Add one new endpoint per rail.
    branches={}
    foil={}
    base=read(BASE/'power-foil.json')
    for net,table in zip(ENDS,(BASE/'branch-changes.json',EXT),strict=True):
        row=read(table)['groups'][net]
        sources={t['source']for t in row['paths']}
        assert len(sources)==1 and row['amp']==.1
        row['paths'].append(dict(source=sources.pop(),sink=ENDS[net]))
        paths=update(pcb,thin,net,row)
        branches[net]=paths
        worst=max(paths['paths'],key=lambda x:x['reduced']['mohm'])
        base['groups'][net].update(source=worst['source'],sink=worst['sink'])
        foil[net]=foil_row(thin,net,base,paths)
    foil['HREF']=foil_row(thin,'HREF',base)
    # At the two new midpoints the entire path is in series. A 100 µA probe is a diagnostic only.
    for net,(a,b)in SERIES.items():
        foil[net]=analyze('power',thin,(net,a,b,net,1.e-4,.075,None,'series'))
    return branches,foil


def solve():
    claim=stamp()
    pcb,copper=match()
    thin=finish(pcb)
    groups,foil=basis(pcb,thin)
    old=read(BASE/'power-ports.json')['groups']
    tables={}
    ports={}
    cross={}
    for net in KEYS:
        names=labels(net,old.get(net))
        print('network_early.py',net,names,flush=True)
        group,tiles=response(thin,net,names,.075)
        ports[net]=group
        tables[net]=tiles
        cross[net]={}
        for desc,board,step in (('nominal',pcb,.075),('coarse',thin,.1)):
            row,_=response(board,net,names,step)
            cross[net][desc]=row
    assert stamp()==claim
    return dict(**claim,groups=groups,foil=foil,copper=copper,ports=ports,comparison=cross),tables


def verify():
    record=read(E/'ports.json')
    assert all(record[k]==v for k,v in stamp().items())
    assert record['copper']==match()[1] and record['table']==sha(E/'ports.npz')
    assert set(record['groups'])==set(ENDS)
    assert set(record['ports'])==set(record['foil'])==set(KEYS)
    assert all(len(set(row['sinks']))==len(row['sinks'])for row in record['ports'].values())
    with np.load(E/'ports.npz',allow_pickle=False) as tiles:
        assert set(tiles.files)==set(KEYS)
        for net,row in record['ports'].items():
            q=tiles[net]
            assert np.isfinite(q).all()and q.shape==(row['rows'],4+len(row['elements']))
            assert row['grid_mm']==.075 and row['residual']<1.e-6
            a=np.array(row['terminal_ohm'])
            assert np.linalg.eigvalsh((a+a.T)*.5).min()>0
            expect=np.array([a[i,j]if i==j else a[i,j]+a[j,i]for i,j in row['elements']])
            assert max(abs(q[:,4:].sum(axis=0)-expect))<max(1.e-9,.00003*a.max())
            if net in ADDED:assert abs(a[0,0]-.001*record['foil'][net]['mohm'])<1.e-8
            for mode,trial in record['comparison'][net].items():
                assert trial['sinks']==row['sinks']and trial['anchor']==row['anchor']
                assert trial['residual']<1.e-6 and trial['grid_mm']==(.075 if mode=='nominal'else .1)
            assert not record['foil'][net]['warnings']
    print('network_early.py verified',len(record['copper']),[(k,g['worst_mohm'],g['within_copper_budget']) for k,g in record['groups'].items()])


def run(check_only):
    if not check_only:
        doc,tables=solve()
        npz=E/'ports.npz'
        if not npz.exists():np.savez_compressed(npz,**tables)
        with np.load(npz,allow_pickle=False)as orig:
            assert set(orig.files)==set(KEYS)
            assert all(np.array_equal(orig[k],q)for k,q in tables.items())
        save('ports.json',dict(**doc,table=sha(npz)))
    verify()


if __name__=='__main__':
    assert __debug__
    run('--check'in sys.argv)
