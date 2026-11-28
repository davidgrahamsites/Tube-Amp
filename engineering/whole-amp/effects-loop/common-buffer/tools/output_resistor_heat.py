"""CB-056. Measure PA340 and resistor loss in the same protected audio circuit."""
from hashlib import sha256
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch

import numpy as np

from integrated_charger import DeckReady
from isolation_trade import RESISTANCE
from receiver_tolerances import component,gain
from charge_ready import measure


def deck(sic,diode,resistance,feedback,local,location,rail,frequency,input_caps=(560,150)):
    decks=[]
    audio=gain.audio
    def stiff_supply(args,**options):
        settings=list(args)
        settings[0]=frequency
        settings[4]=location=="mixer"
        settings[6]=rail
        return audio(tuple(settings),raw=None)
    def capture(net):
        for name,value in [('RISO',resistance),('CENTRY8',f'{input_caps[0]}p'),('CMID8',f'{input_caps[1]}p'),
                           ('CLOCAL8',f'{local}p'),('RLOW2',feedback)]:
            net=component(net,name,value)
        assert f'VREC supply 0 {rail}' in net and ('RSHORT FX_RETURN 0 .1' in net)==(location=='mixer')
        if location=='port':
            net=net.replace('* normal port','Rshort_port port 0 .1')
            assert 'Rshort_port port 0 .1' in net
        decks.append(net)
        raise DeckReady
    spec=(sic,diode,'audio',None,680,4559,('tone',135,True,2.16,2.16,None,0,False))
    try:
        with patch.object(gain,'audio',stiff_supply),patch.object(gain,'_load',capture):
            measure(spec,top_ohm=40400,charger_pf=(20,20))
    except DeckReady:
        pass
    assert len(decks)==1
    return decks[0]


def run(job,input_caps=(560,150)):
    sic,diode,resistance,feedback,local,location,rail,frequency=job
    net=deck(*job,input_caps=input_caps)
    gain.sp.load(net)
    nodes=('v(preout)','v(coupling)','v(supply)','i(vhv8)','i(vchip)','v(fx_return)')
    gain.sp.cmd('op')
    gain.sp.cmd('save '+' '.join(nodes))
    step=1/(320*frequency)
    stop=40/frequency
    gain.sp.cmd(f'tran {step} {stop} 0 {step}')
    t=np.asarray(gain.sp.vector('time'))
    assert t[-1]>=stop*(1-1e-8)
    grid=np.linspace(stop-10/frequency,stop,4096,endpoint=False)
    pre,post,vrail,irail,ichip,mix=[np.interp(grid,t,gain.sp.vector(n)) for n in nodes]
    v=pre-post
    power=float(np.mean(v*v/resistance))
    chip=float(np.mean(vrail*irail-pre*ichip))
    gain.sp.cmd('destroy all')
    return dict(RISO_ohm=resistance,feedback_ohm=feedback,local_pF=local,location=location,rail_V=rail,frequency_Hz=frequency,
         energy_window_ms=10000/frequency,bank_W=power,bank_peak_V=float(max(abs(v))),bank_peak_mA=float(1000*max(abs(v))/resistance),
         PA_W=chip,PA_peak_mA=float(1000*max(abs(ichip))),case_budget_C=60+(chip+.8)*5,
         equal_part_W=power/4,peak_mix_V=float(max(abs(mix))),deck_sha256=sha256(net.encode()).hexdigest())


if __name__=='__main__':
    sic,diode,fb,local=sys.argv[1:]
    jobs=product((sic,),(diode,),(RESISTANCE*.985,RESISTANCE*1.015),(int(fb),),(int(local),),
                 ('loaded','port','mixer'),(300,310,320),(20,1000,20000))
    with multiprocessing.get_context('spawn').Pool(4,maxtasksperchild=1) as pool:
        rows=pool.map(run,jobs,chunksize=1)
    (gain.MODULE/'results/output-resistor-heat.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
