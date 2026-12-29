"""CB-482. Read simultaneous device voltage and current at preamp cutoff closure."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import check_preamp_start_pass as p

def instrument(deck):
    # Orient every series probe from the raw screen toward the pass stage.
    # The reverse body diode is therefore sensed at its cathode.
    parts={
      'Scut screen aftercut': 'Vsupply screen cb482port 0\nVsw cb482port cb482sw 0\nScut cb482sw aftercut',
      'Dbody aftercut screen': 'Vbody cb482port cb482body 0\nDbody aftercut cb482body',
      'Cstray screen aftercut': 'Vcap cb482port cb482cap 0\nCstray cb482cap aftercut',
      'Bdark screen aftercut': 'Vdark cb482port cb482dark 0\nBdark cb482dark aftercut'}
    for old,new in parts.items():
        assert deck.count(old)==1,old
        deck=deck.replace(old,new)
    return deck


def stress(t,w,before,r):
    t=t-p.start.REQUEST;watch=(t>=0)
    t=t[watch];v=lambda key:np.asarray(p.sp.vector(key))[watch]
    at=lambda key:w[key][watch]
    gates=[at('xpre.g')-at('xpre.mid'),at('xpre.g2')-at('xpre.s')]
    volts=[v('v(screen)')-at('aftercut'),at('xpre.d')-at('xpre.mid'),at('xpre.mid')-at('xpre.s'),at('xpre.regin')-at('pre')]
    currents=[v('i(vsw)'),v('@m.xpre.m1[id]'),v('@m.xpre.m2[id]'),v('@b.xpre.breg[i]')]
    output={'sample_end_after_request_s':float(t[-1]),'before_request':before,'devices':{}}
    supply,sw,cap,body,dark=[v('i(v'+key+')') for key in ('supply','sw','cap','body','dark')]
    stage=at('stage_input_A')
    balance=np.abs(supply-sw-cap-body-dark)
    through=np.abs(supply-stage)
    k=np.argmax(sw)
    def sample(i):
        return {key:float(val[i]) for key,val in (
            ('time_after_request_s',t),('switch_V',volts[0]),('switch_A',sw),('stray_cap_A',cap),
            ('body_A',body),('dark_A',dark),('supply_A',supply),('stage_A',stage))}
    close=np.flatnonzero(sw>.1)
    previous=max(0,close[0]-1)
    # Last preclosure sample captures charge available on the 1 nF package model.
    energy=.5e-9*volts[0][previous]**2
    vals=sw-.1
    fractions=(vals[:-1]>0).astype(float)
    crossing=vals[:-1]*vals[1:]<0
    rising=crossing&(vals[:-1]<0)
    falling=crossing&(vals[:-1]>0)
    fractions[rising]=vals[1:][rising]/(vals[1:][rising]-vals[:-1][rising])
    fractions[falling]=vals[:-1][falling]/(vals[:-1][falling]-vals[1:][falling])
    output['cutoff_port']={'switch_peak':sample(k),'before_switch':sample(previous),
        'stage_peak':sample(np.argmax(stage)),
        'max_supply_minus_sum_of_parallel_branches_A':float(max(balance)),
        'max_supply_minus_stage_A':float(max(through)),
        'max_switch_probe_minus_ngspice_device_read_A':float(max(abs(sw-v('@scut[i]')))),
        'model_1nF_energy_before_closure_J':float(energy),
        'switch_time_above_100mA_s':float(np.dot(fractions,np.diff(t))),
        'discharge_energy_first_10us_J':float(np.trapezoid(np.maximum(0,sw[t<10e-6]*volts[0][t<10e-6]),t[t<10e-6]))}
    assert max(balance)<1e-6 and max(through)<1e-6,(max(balance),max(through))
    for name,voltage,current in zip(('cutoff_switch','upper_MOS','lower_MOS','regulator'),volts,currents):
        power=voltage*current
        entry={'signed_voltage_V':[float(min(voltage)),float(max(voltage))],
               'signed_current_A':[float(min(current)),float(max(current))],
               'dissipated_energy_in_capture_J':float(np.trapezoid(np.maximum(0,power),t))}
        for label,k in [('peak_current',np.argmax(current)),('peak_voltage',np.argmax(voltage)),('peak_power',np.argmax(power))]:
            entry[label]={'after_request_s':float(t[k]),'V':float(voltage[k]),'A':float(current[k]),'W':float(power[k])}
        output['devices'][name]=entry
    for name,gate in zip(('upper_MOS','lower_MOS'),gates):
        output['devices'][name]['signed_gate_V']=[float(min(gate)),float(max(gate))]
    bad=np.flatnonzero((np.abs(gates[0])>20)|(np.abs(gates[1])>20)|(volts[-1]>40))
    output['first_rating_violation_s']=float(t[bad[0]]) if len(bad) else None
    return output


def solve(job,ref,diode):
    name,delay,step=job
    old=p.sp.cmd;old_install=p.install
    def cmd(s):
        if s.startswith('save i(va)'):
            s+=' i(vsupply) i(vsw) i(vcap) i(vbody) i(vdark) v(screen) @scut[i] @m.xpre.m1[id] @m.xpre.m2[id] @b.xpre.breg[i]'
        return old(s)
    def sense(source,series,step,model,params,cal):
        p.start.trial((source,model,params,False,True,step))
        return {}
    with patch.object(p,'install',lambda *args:instrument(old_install(*args))),patch.object(p.sp,'cmd',cmd),patch.object(p,'metrics',stress),patch.object(p,'measure',sense):
        return p.run((ref,diode,name,132,False,(-2.5,-4.5),646,delay,1,step,7.1))

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('us1m',type=Path);args=parser.parse_args()
    ref=json.loads(p.start.REFERENCE.read_text())
    jobs=[('132 V',0,25e-6),('132 V refined',0,12.5e-6),('132 V delay 1 ms',.001,25e-6),('upper reference only',.001,25e-6),('lower reference only',.001,25e-6),('132 V delay 50 ms',.050,25e-6)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(partial(solve,ref=ref,diode=args.us1m),jobs))
    for r in rows:
        if 'unresolved' in r:print(r['name'],r['unresolved'],flush=True);continue
        print(r['name'],r['pass']['first_rating_violation_s'],r['pass']['devices']['cutoff_switch'],flush=True)
    sources=[Path(__file__),Path(p.__file__),p.HD/'sources/ATL431A_TRANS.LIB']
    (p.SIM/'preamp-start-stress.json').write_text(json.dumps(dict(checkpoint='CB-482',hardware_verified=False,
    scope='First 100 ms after request. Independent zero-volt meters read the switch, stray capacitor, body diode, leakage path and net cutoff input. Positive current flows from the raw screen to the preamp. The body diode has no charge-storage parameter. Cutoff is a behavioral switch, so its VGS and semiconductor switching loss are outside this model. MOS currents are ngspice device drain currents; explicit external parasitic capacitors and protection diodes have their own paths. LM317L-N is a current-source surrogate. Results past an absolute rating violation diagnose lost protection only.',
    source_sha256={f.name:sha256(f.read_bytes()).hexdigest() for f in sources},runs=rows),indent=1,allow_nan=False)+'\n')

if __name__=='__main__':main()
