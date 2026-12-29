"""Independently reconstruct output harmonics from saved cycles and audit every crossing."""
import csv
import json
from math import isclose,pi,acos
from pathlib import Path
from hashlib import sha256
from html.parser import HTMLParser
from xml.etree import ElementTree as ET
import numpy as np
from metrics import crest,markers,spectrum
from schedule import CLEAN,DRIVE
from reader import E,HERE,render
from plots import distortion,crests

class Links(HTMLParser):
    def handle_starttag(self,tag,attrs):
        for name,value in attrs:
            if name not in ('href','src'):continue
            path,_,anchor=value.partition('#')
            target=(HERE/(path or 'index.html')).resolve()
            assert target.is_file(),target
            if anchor:
                assert 'id="'+anchor+'"' in target.read_text(),value

def checks(q):
    assert not q.get('hardware_verified',False)
    assert sha256((HERE.parent/'evidence'/q['source']).read_bytes()).hexdigest()==q['source_sha256']
    for name,signature in q['assembly_hashes'].items():
        assert sha256((HERE/name).read_bytes()).hexdigest()==signature,name
    phase=np.arange(256)*2*pi/256
    assert abs(crest(np.cos(phase))-100*acos(.98)/pi)<.02
    assert crest(np.clip(np.sin(phase),-.7,.7))>12
    cal=spectrum(np.tile(np.sin(phase)+.04*np.sin(2*phase)+.03*np.sin(5*phase),10),10)
    assert isclose(cal['THD_pct'],5.,abs_tol=1e-9)
    assert isclose(cal['fundamental_W'],.0625,abs_tol=1e-9)
    assert np.isclose(cal['total_AC_W'],.0625*(1+.05**2))
    basis=np.exp(-1j*np.arange(1,11)[:,None]*phase)
    count=0
    for role in ('sweep','long_controls'):
        for pair in q[role]:
            assert [r['steps'] for r in pair['runs']]==[128,256]
            assert len(set(r['fixture'] for r in pair['runs']))==1
            for run in pair['runs']:
                assert run['stop_s']==(.05 if role=='sweep' else .30)
                assert run['cycles']==(10 if role=='sweep' else 100)
                assert len(run['windows'])==2
                for w in run['windows']:
                    h=np.array(w['H1_to_H10_Vrms'])
                    assert isclose(h[0]**2/8,w['fundamental_W'],abs_tol=1e-10)
                    assert isclose(100*np.linalg.norm(h[1:])/h[0],w['THD_pct'],abs_tol=1e-10)
                    assert abs(w['source']['THD_pct']-w['ideal_at_vertices']['THD_pct'])<1e-6
                    assert sum(h*h)/8<=w['total_AC_W']+1e-10
                recon=abs(basis@np.array(run['phase_average_V']))*np.sqrt(2.)/256
                assert np.max(abs(recon-h))<1e-9
                count+=1
    assert q['solver_runs']==count==60+2*len(q['paired_match_levels_mVpk'])
    assert q['windows']==2*count
    assert q['span_pass']+q['span_fail']==count//2
    for ch,grid in [('clean',CLEAN),('drive',DRIVE)]:
        series=[s for s in q['sweep'] if s['channel']==ch]
        levels=[s['input_mVpk'] for s in series]
        assert levels==sorted(set(levels)) and set(grid)<=set(levels)
        reported=[r for r in q['markers'] if r['channel']==ch]
        assert markers(series)==reported
        for limit in (1.,5.):
            hits=set()
            for run in (0,1):
                for window in (0,1):
                    active=np.array([s['runs'][run]['windows'][window]['THD_pct']>=limit for s in series])
                    hits.update((levels[i],levels[i+1]) for i in np.flatnonzero(np.diff(active)))
            assert hits=={tuple(r['input_mVpk']) for r in reported if r['key']=='THD_pct' and r['threshold']==limit}
    assert len(list(csv.DictReader((E/'harmonics.csv').open())))==2*count
    assert len(list(csv.DictReader((E/'cycles.csv').open())))==256*count
    text=(HERE/'index.html').read_text()
    assert render(q)+'\n'==text
    Links().feed(text)
    for filename,expected in [('crests.svg',crests(q)),('distortion.svg',distortion(q))]:
        assert (E/filename).read_text()==expected
        ET.parse(E/filename)
    print('Verified',count,'transients,',2*count,'windows,',10*count,'reconstructed terms and',len(q['markers']),'observed brackets. No physical tests.')

if __name__=='__main__':
    checks(json.loads((E/'results.json').read_text()))
