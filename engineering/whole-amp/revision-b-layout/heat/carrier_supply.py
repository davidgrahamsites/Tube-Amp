"""Run additional current through the positive regulated U6 path. Verify the altered bank deck."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import rectifiers as r
import aux_limits as limits

a=r.aux
HERE=Path(__file__).resolve()
AUX=a.E/'aux-currents.json'
BOUND=a.E/'aux-limits.json'
POWER=r.E/'loss-rectifier.json'
POINTS=(61,60,102,103,453,86,87,24)
ADDED_MA=(0,25,30,35)


def exercise(index,source,load,extra):
    """Let the existing positive_regulated path carry the load from U6 back to IP."""
    raw=a.DEL.bank_deck
    feed=r.J.budget.BASE
    captures=[]
    mutations=[]
    def change(case,audio,*args,**kwargs):
        assert abs(audio-load['extra_U6_A'])<1.e-12
        return feed(case,audio+extra,*args,**kwargs)
    def inspect(*args,**kwargs):
        text,demand=raw(*args,**kwargs)
        old=load['raw_A']
        assert abs(demand['IN']-old['IN'])<1.e-12 and abs(demand['IP']-old['IP']-extra)<2.e-11
        # Restoring only the positive ramp endpoint must recover the entire former input deck.
        line,=[q for q in text.splitlines()if q.startswith('IP ')]
        left,amp=line.rsplit(' ',1)
        assert line.startswith('IP load_p load_g ') and amp.endswith(')')
        assert abs(float(amp[:-1])-demand['IP'])<2.e-11
        original=text.replace(line,f"{left} {old['IP']:.12g})")
        assert sha256(original.encode()).hexdigest()==source['digest'],(index,old,line)
        mutations.append(dict(before=source['digest'],after=sha256(text.encode()).hexdigest(),
             positive_A=demand['IP'],negative_A=demand['IN']))
        return text,demand
    def observe(*args,**kwargs):
        result=r.BASE(*args,**kwargs)
        captures.append(r.extract(result))
        return result
    with (TemporaryDirectory() as folder, redirect_stdout(io.StringIO()),
          patch.object(r.J.budget,'BASE',change),patch.object(a.DEL,'bank_deck',inspect),
          patch.object(r.J.trial,'SOLVE',observe)):
        changed=r.J.fixed(Path(folder),index)
    captured,=captures
    assert len(mutations)==1+len(changed['precision_retries'])
    assert changed['digest']==mutations[-1]['after']==captured['model_hash']
    assert (changed['digest']==source['digest'])==(extra==0.)
    assert changed['raw_A']==source['raw_A'] and changed['line_V']==source['line_V']
    assert abs(captured['winding_rms_A']-changed['rms_A'])<1.e-7
    assert abs(captured['rms_A']-changed['rms_A'])<.001
    return dict(deck=mutations[-1],retries=changed['precision_retries'],meter=captured,
          row={k:changed[k]for k in ('digest','pos_V','neg_magnitude_V','rms_A','KCL_A','max_feed_A',
                  'U4_input_V','U5_input_V','watts','checks','case','line_V','tap','path','empty','added_A','old','raw_A',
                  'prior_raw_A','pickup_raw_A','jack_raw_A','esr','index')})


class Supply:
    def __init__(self,folder):
        self.folder=folder/'u6-extra'
        self.folder.mkdir(exist_ok=True)
        self.manifest=a.TRIAL.trial_manifest()
        self.source=r.read(a.SOURCE)
        self.currents=r.read(AUX)
        self.limits=r.read(BOUND)
        self.meter=r.read(POWER)
        self.inputs={p.name:r.sha(p) for p in [*a.INPUTS,AUX,BOUND,POWER,HERE,Path(r.__file__),Path(limits.__file__)]}
        assert all(self.inputs[p]==h for p,h in self.currents['hashes'].items())
        assert self.inputs[a.SOURCE.name]==self.meter['source_hash']
        assert self.inputs['rectifiers.py']==self.meter['reader_hash']
        self.signature=sha256(repr(sorted(self.inputs.items())).encode()).hexdigest()

    def query(self,i,ma,read_only=False):
        row=self.source['rows'][i]
        load=self.currents['rows'][i]
        assert row['index']==load['index']==i and row['digest']==load['digest']==self.limits['rows'][i]['digest']
        assert type(ma)==int and 0<=ma<=100
        path=self.folder/f"{i}-{ma}-{self.signature[:20]}.json"
        if not path.exists():
            assert not read_only,(i,ma)
            with patch.object(a.TRIAL,'trial_manifest',lambda:self.manifest):
                probe=exercise(i,row,load,ma*.001)
            record=dict(signature=self.signature,index=i,increment_mA=ma,**probe)
            tmp=path.with_suffix('.new')
            r.dump(tmp,record)
            tmp.replace(path)
            s=probe['row']
            print('carrier_supply.py',i,ma,s['pos_V'][0],s['neg_magnitude_V'][0],s['rms_A'],s['KCL_A'],flush=True)
        rec=r.read(path)
        assert rec['signature']==self.signature and rec['index']==i and rec['increment_mA']==ma
        assert row['digest']==rec['deck']['before'] and rec['row']['digest']==rec['deck']['after']
        return rec


if __name__=='__main__':
    supply=Supply(Path(sys.argv[1]))
    for i in list(map(int,sys.argv[2:])) or POINTS:
        for m in ADDED_MA:
            supply.query(i,m)
