"""Export control positions, affected carrier pins and direct signal paths. All outputs are local."""
from collections import Counter,defaultdict
from html import escape
from hashlib import sha256
import csv,sys,json
from netmap import controls
from carrier_interface import attach,differences,F
from fault_hold import pins
from records import D,E,to_csv

def defaults():
    body=pins((False,False,False,True,False),(True,False,False,False),False,False,False)
    ref={n:('High'if x else'Low')for n,x in body.items()}
    ref.update(RAW='14.5 to 15.4 V trial',VP='14.25 V minimum for play',VA='Held U1 rail',
        GND='Local return',V3='3.3 V regulated',T1='Low',RUN='High only on good rails',
        MODE_BD='High',MUTE='High',SDZ='Low',FAULTZ='High if clear',G4='High',G5='High',
        DRIVE6='Low',DRIVE7='Low',DRIVE8='Low',DRIVE11='High after R0 releases',
        GOOD_RUN='High',GOOD_F='High',GATE9='High',GATE10='High',SD_DRV='Low',MUTE_DRV='High',
        SHUNT_GATE='High during restart hold, then low',IN3='Current limited',IREF='LED path open',
        SINK_D='Q6 off',LED_RETURN='Q6 off',BIAS_ON='K1 open',AC_ON='K2 open',
        LINP='K3 open, PARK connected',LINN='K4 open, PARK connected',
        E_SEND='V3 through 5.1 kΩ',M_SEND='V3 through 5.1 kΩ',P_SEND='V3 through 5.1 kΩ')
    return ref

def export():
    with (E/'parts-two.csv').open()as stream:buy={x['tag']:x for x in csv.DictReader(stream)}
    m=controls()
    assert Counter(x['tag']for x in m.entries.values())==Counter({k:int(v['count'])for k,v in buy.items()})
    original=attach(m)
    old=differences(m,original)
    net=defaultdict(lambda:defaultdict(list))
    components=[]
    for ref,entry in m.entries.items():
        tag=entry['tag']
        p=buy.get(tag,{})if entry['scope']=='Control'else {}
        desc=p.get('model',tag)
        pc=entry['pins']
        components.append(dict(ref=ref,scope=entry['scope'],tag=tag,model=desc,code=p.get('China',''),
           pins=' · '.join(k+' '+v for k,v in pc.items()),note=entry['note']))
        for k,v in pc.items():
            role='source'if k in entry['outputs']else'sink'if k in entry['inputs']else'link'
            net[v][role].append(ref+'.'+k+(' ('+tag+')'if role=='link'else''))
    start=defaults()
    rows=[]
    for name in sorted(net):
        d=net[name]
        if not name.startswith('NC'):assert sum(len(v)for v in d.values())>=2,name
        nd=start.get(name,'Open'if name.startswith('NC')else'Analog or passive')
        rows.append(dict(signal=name,source=', '.join(d['source']),sink=', '.join(d['sink']),
                         link=', '.join(d['link']),settled=nd))
    return m,old,components,rows

def table(caption,heads,rows):
    text=lambda x:escape(str(x)) if x else '—'
    part=lambda names,cell:'<tr>'+''.join('<'+cell+'>'+text(v)+'</'+cell+'>'for v in names)+'</tr>\n'
    return '<div class="table-wrap"><table><caption>'+caption+'</caption><thead>'+part(heads,'th')+'</thead><tbody>\n'+''.join(
        part(row,'td')for row in rows)+'</tbody></table></div>\n'

def page(old,parts,nets):
    t=(D/'index.html').read_text().split('<main>')[0]
    t=t.replace('Return control and fault timing','Two-timer pin table')
    t+='<main><p class="eyebrow">Two-timer comparison · December 26, 2026</p><h1>Trace the proposed control connections</h1>'
    t+='<p class="notice"><strong>HOLD.</strong> Use this as a logical cross-check. Keep the existing carrier intact. Read the <a href="circuit.html">circuit notes</a> before assigning a footprint. All pins on one signal share one node. Series parts separate nodes. The source and sink columns describe the intended function. A bidirectional contact can pass current either way.</p>'
    t+='<nav aria-label="Tables"><a href="#carrier">Carrier changes</a><a href="#wires">Signal table</a><a href="#positions">Pin table</a><a href="evidence/two-timer.json">Logical pins</a></nav>'
    t+='<h2 id="carrier">Compare the sealed drawing</h2><p>J2.1 stays the incoming feed. Move every listed VP connection behind D1. Move U1.8 and C3.1 to VA. Remove R10 and R13 in the new copy. The archived C25 remains 100 nF. Use CX27B for the third VP bulk capacitor. Match the table with <a href="evidence/changes.csv">changes.csv</a>.</p>'
    t+=table('Changed pins and values, including the original open U2.16 marker',['Pin','Original net','Proposed net','Original value','Proposed value'],[list(r.values())for r in old])
    t+='<h2 id="wires">Start with all three requests open</h2><p>The default state assumes valid rails, no active fault, an open audio path and a completed R0 delay. During startup, R0 stays low and the discharge path stays on. A label such as R1 without a pin number in the signal column means the supervisor output. R1.1 identifies resistor R1 pin 1. See <a href="evidence/interconnect.csv">interconnect.csv</a>.</p>'
    t+=table('Endpoints and settled state',['Signal','Source','Sink','Passive links and terminals','Settled state'],[list(x.values())for x in nets])
    t+='<h2 id="positions">Read each part by its pin number</h2><p>R values use Ω, kΩ and MΩ. C values use pF, nF and µF. In value tags, 43k2 means 43.2 kΩ. Diodes D1 and D2 use A for anode and K for cathode until land numbers are assigned. The three switches use A and B as temporary contact ends. The control count excludes the inherited supply, optical and audio parts. See <a href="evidence/positions.csv">positions.csv</a>.</p>'
    t+=table('Pin and net list',['Reference','Scope','Value or tag','Part','Pins and signals','Check'],[[x[k]for k in ('ref','scope','tag','model','pins','note')]for x in parts])
    t+=r'<h2>Check the passive paths</h2><p>\(R_{\rm SET}=2(33\,\mathrm{k\Omega})+5.1\,\mathrm{k\Omega}+1\,\mathrm{k\Omega}\). The output uses \(267\parallel267=133.5\,\Omega\). Four branches give \(2(1100)/4=550\,\Omega\). Each logic feed has \(102\,\mathrm{k\Omega}\) in series.</p>'
    t+='<h2 id="key">Vocabulary</h2><dl><dt>Signal</dt><dd>A named electrical node.</dd><dt>Source</dt><dd>A driver or supply output.</dd><dt>Sink</dt><dd>A receiving pin.</dd><dt>Open</dt><dd>A pin left unconnected.</dd><dt>Scope</dt><dd>The drawing or study that owns the position.</dd></dl></main></body></html>\n'
    return t

def products():
    m,changes,parts,nets=export()
    logical=dict(hold=True,hardware_verified=False,source_sha256=sha256(F.read_bytes()).hexdigest(),components=m.entries)
    return {E/'positions.csv':to_csv(parts),E/'interconnect.csv':to_csv(nets),E/'changes.csv':to_csv(changes),
            E/'two-timer.json':json.dumps(logical,indent=1)+'\n',D/'pin-table.html':page(changes,parts,nets)}

if __name__=='__main__':
    if sys.argv[1:]not in (['--write'],['--check']):raise SystemExit('Supply --write or --check')
    for where,content in products().items():
        if sys.argv[1]=='--check':assert where.read_text()==content,where
        else:where.write_text(content)
        print(where.name,len(content))
