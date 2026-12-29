"""Solve one modified CB-355 circuit. Check both floating cathodes and the output."""
from hashlib import sha256
from math import isfinite
import circuit as c
import regulator as dc

MIN_I=35e-6
MAX_I=.1
MAX_V=36.
LIM=.625
KCL=dc.KCL

def adapt(row,base,pair):
    assert base['gate_factor']==1. and not base['extra_bleed']
    net,original,sensitivity,_=dc.build(row,base)
    deck=c.feeds(net,pair)
    return deck,original['topology'],sensitivity,sha256(deck.encode()).hexdigest()

def evaluate(row,base,pair):
    deck,topology,s,identity=adapt(row,base,pair)
    sp=dc.series.p.sp
    try:
        d=dc.series.p.op(deck,dc.series.NODES)
        cathodes=[-float(sp.vector(f'i(e.{key}.e_k)')[-1])for key in ('xref','xref2')]
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    volt=d['out']
    config=base['profiles'][row['profile']]
    regulator=(d['s']-d['regin'])/s['source_ohm']-config['iadj']
    dV=d['regin']-volt
    power=dV*regulator+config['iadj']*(dV+config['vref'])
    upper=(volt-d['adj'])/config['rset']
    heater=base['topology']['heater_divider_ohm']
    load=volt*(1/row['resistance_ohm']+1/heater+sum(1/k for k in dc.SENSE))
    if not row['cold']:load+=volt/36200
    if base['extra_monitors']:load+=(volt-dc.PEDESTAL)*(1/dc.PICKUP+1/(dc.PICKUP+dc.LINK_MAX))
    load-=base['upward_leakage']
    refs=[]
    for i,(gate,src,ref,tap)in enumerate((('g','mid','gref','ref'),('g2','s','gref2','ref2'))):
        gateV=d[gate]-d[src]
        v=d[ref]-volt
        feed=(d['in']-d[ref])/pair[i]
        back=(d[gate]-d[ref])/topology['gate_resistor_each_ohm']
        sense=(d[ref]-d[tap])/topology['reference_upper_ohm']
        actual=cathodes[i]
        error=feed+back-sense-actual
        assert abs(error)<KCL and isfinite(actual)
        refs.append(dict(gate_V=gateV,reference_V=v,cathode_A=actual,cathode_W=v*actual,
            input_A=feed,back_A=back,tap_A=sense,kcl_A=error,
            feed_W=feed**2*pair[i],gate_resistor_W=back**2*topology['gate_resistor_each_ohm']))
    direct=sum(z['input_A']+z['back_A']for z in refs)
    error=regulator+direct-upper-load
    assert abs(error)<KCL
    flags=dict(regulator=regulator<dc.LOAD,dropout=dV<3,differential=dV>40,
               output=volt>=dc.CEILING,regulator_power=power>LIM,
               gate=any(abs(z['gate_V'])>=20 for z in refs),
               cathode_low=min(cathodes)<MIN_I,cathode_high=max(cathodes)>MAX_I,
               reference=any(z['reference_V']>MAX_V or z['reference_V']<2.5 for z in refs))
    return dict(deck=identity,source={k:row[k]for k in ('raw_V','detector','profile','cold','pass_fault',
          'sensitivity_index','cutoff_ohm','resistance_ohm')},feeds_ohm=list(pair),
          output_V=volt,regulator_A=regulator,differential_V=dV,power_W=power,
          upper_A=upper,return_A=load,bypass_A=direct,kcl_A=error,references=refs,
          flags=[k for k,v in flags.items()if v])

def extremes(results):
    refs=[item for q in results for item in q['references']]
    weakest=min(results,key=lambda r:r['regulator_A'])
    coldest=min(results,key=lambda r:min(x['cathode_A']for x in r['references']))
    indexed=[]
    def identify(r):
        if r not in indexed:indexed.append(r)
        return indexed.index(r)
    return dict(weak_regulator=identify(weakest),weak_cathode=identify(coldest),cases=indexed,
      regulator_min_A=weakest['regulator_A'],regulator_max_A=max(q['regulator_A']for q in results),
      min_drop_V=min(q['differential_V']for q in results),max_drop_V=max(q['differential_V']for q in results),
      max_output_V=max(q['output_V']for q in results),max_regulator_W=max(q['power_W']for q in results),
      max_kcl_A=max(abs(q['kcl_A'])for q in results+refs),
      max_abs_gate_V=max(abs(z['gate_V'])for z in refs),
      min_cathode_A=min(z['cathode_A']for z in refs),max_cathode_A=max(z['cathode_A']for z in refs),
      min_reference_V=min(z['reference_V']for z in refs),max_reference_V=max(z['reference_V']for z in refs),
      max_feed_W=max(z['feed_W']for z in refs),max_back_W=max(z['gate_resistor_W']for z in refs),
      max_cathode_W=max(z['cathode_W']for z in refs))
