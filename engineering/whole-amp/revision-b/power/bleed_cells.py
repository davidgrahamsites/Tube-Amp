"""Compare isolated bleeder strings with paralleled stages at fixed bank voltage."""
from itertools import product
from math import isclose
from pathlib import Path
from hashlib import sha256
import json

E=Path(__file__).resolve().parents[1]/'evidence'
NOM=220000.
ARMS=(('R501','R544','R545','R502'),('R546','R547','R548','R549'))
ORDER='FMP200JR-52-220K'



def parallel(values):
    if not values:return None
    if min(values)==0:return 0.
    return 1/sum(1/r for r in values)


def distribute(values,style,state,index,v):
    """Analytical series/parallel DC split. One failed component, all links intact."""
    r=list(values)
    if state=='open':r[index]=None
    if state=='short':r[index]=0.
    loss=[]
    working=[]
    gap=0.
    if style=='crossed':
        # Two sets of four with all three inner junctions tied by ideal wires.
        sections=[[r[j],r[j+4]] for j in range(4)]
        banks=[parallel([q for q in arm if q is not None]) for arm in sections]
        total=sum(banks)
        for g,pair in zip(banks,sections,strict=True):
            voltage=v*g/total
            for item in pair:
                if item is None:gap=voltage
                elif item:
                    loss.append(voltage**2/item)
                    working.append(voltage)
    else:
        legs=[r] if style=='existing' else [r[:4],r[4:]]
        paths=[]
        for shoulder in legs:
            if None in shoulder:
                gap=v
                continue
            resistance=sum(shoulder)
            paths.append(resistance)
            for x in shoulder:
                working.append(v*x/resistance)
                loss.append((v/resistance)**2*x)
        total=parallel(paths)
    amps=v/total if total else 0.
    assert isclose(sum(loss),amps*v,abs_tol=1.e-10)
    return dict(eq_ohm=total,bank_A=amps,bank_W=sum(loss),highest_intact_V=max(working,default=0.),
                hottest_W=max(loss,default=0.),open_gap_V=gap)


def envelope(style,state,tol,v):
    n=2 if style=='existing' else 8
    events=range(n) if state!='normal' else [None]
    nominal=distribute([NOM]*n,style,state,events[0],v)
    samples=[]
    for fault in events:
        for p in product((1-tol,1+tol),repeat=n-(fault is not None)):
            values=[r*NOM for r in p]
            if fault is not None:values.insert(fault,NOM)
            samples.append(distribute(values,style,state,fault,v))
    spans={}
    for k in nominal:
        data=[s[k] for s in samples]
        spans[k]=None if data[0] is None else [min(data),max(data)]
    return dict(style=style,fault=state,tolerance=tol,volts=v,nominal=nominal,
           sampled_endpoints=spans,tests=len(samples))


def detached(v):
    # Open only C30 positive from the power bus. Leave both local strings on their cans.
    # Cross-links let C29 feed the disconnected side through the top and three lower stages.
    tied_return=3*NOM/2
    tied=v*tied_return/(NOM+tied_return)
    assert isclose(tied/v,.6)
    return dict(bus_V=v,cross_link_open_positive_equilibrium_V=tied,
        separate_open_positive_equilibrium_V=0.,separate_connection_each_end=True,
        scope='Ideal DC. Keep the negative ends at zero. Omit sense loads and leakage in the comparison. A terminal separated from its own resistor lead is a different fault.')


def compare():
    stress=max(x['bank_max_raw_V'] for x in json.loads((E/'weld.json').read_text())['rows'])
    rows=[envelope(*args) for args in product(('existing','independent','crossed'),('normal','open','short'),
         (.05,.08),(480.,stress,600.))]
    for q in rows:
        n=q['nominal']
        s=q['sampled_endpoints']
        if q['fault']=='normal':assert isclose(n['eq_ohm'],440000.)
        if q['style']=='independent':
            assert s['highest_intact_V'][1]<230 and s['hottest_W'][1]<.22
            assert n['eq_ohm'] and s['eq_ohm'][0]>340000
            if q['fault']=='open':assert isclose(n['eq_ohm'],880000.)
        if q['style']=='existing' and q['fault']=='open':assert s['eq_ohm'] is None
    # Include the continuous power maximum, including a possible impedance match.
    # For n=3 or 4 active resistors the other resistances always sum to more than one.
    assert 2*(1-.08)>1+.08
    data=json.loads((E/'parallel-ripple.json').read_text())
    for x in data['bleeds']:
        if x['strings']!=2:continue
        row,=[u for u in rows if u['style']=='independent' and u['volts']==x['setting_V'] and
              u['fault']==('normal' if x['state']=='intact' else x['state']) and u['tolerance']==.05]
        upper=row['sampled_endpoints']
        assert isclose(x['power_W'],upper['hottest_W'][1]) and isclose(x['working_V'],upper['highest_intact_V'][1])
    return dict(release=False,hardware_verified=False,parts=ARMS,mpn=ORDER,
        selected='independent',cross_case=[detached(x) for x in (480.,600.)],
        scope='Use four in series on each capacitor. Keep both terminals local and the midpoints separate. Bound intact parts. An open gap can see the full rail. No voltage qualification for a broken component. The 8% interval is a study allowance.',
        samples=sum(q['tests'] for q in rows),rows=rows,
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in
                (Path(__file__),E/'parallel-ripple.json',E/'weld.json')})


if __name__=='__main__':
    report=compare()
    (E/'bleed-cells.json').write_text(json.dumps(report,allow_nan=False,indent=1)+'\n')
    print(report['samples'],[x['sampled_endpoints'] for x in report['rows'] if
                         x['style']=='independent' and x['fault']=='short' and x['volts']==600.])
