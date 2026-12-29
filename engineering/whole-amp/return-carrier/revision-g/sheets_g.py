"""Build the native 20-sheet T05-G schematic outside the project. No changes to A through F."""
import sys,json
from pathlib import Path
from collections import defaultdict
from unittest.mock import patch
from intent_g import target,NAME,HERE
from symbols_g import ed,write
from primitives_g import Draft
import lands_g,signal_g,power_g,logic_g
import project,sheets,parts
TASKS=[
 ('filter','Input filter and bias',signal_g.filter_,'Follow J1 and both U1 sections.'),
 ('contacts','Optical contacts',signal_g.contacts,'Inspect both LED bypass switches.'),
 ('coupling','Bridge input pair',signal_g.coupling,'Check both sides of K3 and K4.'),
 ('command','Bridge control pins',signal_g.bridge,'Trace the three control clamps.'),
 ('legs','Bridge and low winding',signal_g.legs,'Check the floating J3 pair.'),
 ('bypass','Bridge supply',signal_g.bridge_supply,'Follow AVCC, PVCC and the pad.'),
 ('input','Bridge input power',power_g.input_path,'Inspect U5 and the local charge limit.'),
 ('held','Analog hold supply',power_g.held,'Follow the VA bank and C2 release.'),
 ('monitor','Supply monitors',power_g.monitor,'Compare the three trip voltages.'),
 ('current','LED current source',power_g.leds,'Follow the set and limit strings.'),
 ('gates','Local switches',power_g.gates,'Check the gate return pairs.'),
 ('v3','Logic supply',power_g.v3,'Review the regulator start.'),
 ('request','External contacts',logic_g.request,'Check ENABLE, MATCH and PLAY.'),
 ('compare','Signal comparators',logic_g.compare,'Follow the two control outputs.'),
 ('fault','Fault signals',logic_g.fault,'Check STOP with either fault.'),
 ('enable','Command sequence',logic_g.enable,'Verify the interlocks before PLAY.'),
 ('delays','Stage reset delays',logic_g.delays,'Compare R0 through R3.'),
 ('stop','Shutdown logic',logic_g.stop,'Trace the feedback to S.'),
 ('timers','Restart sequence',logic_g.hold,'Check both delay capacitors.')]
TITLE='T05-G    /    Effects return and controlled shutdown'
SMALL={'01_filter','05_legs','06_bypass'}

def cover(s):
    s.text(16,17,'RENEGADE    /    ELECTRIC    /    LOW-VOLTAGE DEVELOPMENT BOARD',1.63,True)
    s.text(16,27,TITLE,2.42,True)
    s.text(16,37,'HOLD    /    Do not order, fabricate, connect or power this board.',1.59,True)
    s.text(16,44,'J1    Signal input      /      J2    Separate 15 V source      /      J3    Floating low winding only      /      J4, J5, J6, J7    External contacts')
    s.text(16,194,'The owner’s test assembly is separate. The high winding and JM907 are outside this drawing.')
    s.text(16,201,'Verify the current limits, charge storage, voltage steps and control timing before any release.')

def drawing(self,paper='A4'):
    text=sheets.contents(self,'A4' if self.name in SMALL else 'A3')
    return text.replace('(rev "T05-A")','(rev "T05-G")')

def run(home):
    assert home.name=='carrier-g'and HERE.parents[3]not in home.parents
    home.mkdir(parents=True,exist_ok=True)
    rows,refs=target()
    local=write(home,rows)
    lands_g.install(home)
    project.create(home)
    pro=home/(NAME+'.kicad_pro')
    prefs=json.loads(pro.read_text())
    for p in prefs['net_settings']['netclass_patterns']:
        if p['pattern']=='BENCH_15V':p['pattern']='VP'
    for net in ('VA','RAW','V3'):prefs['net_settings']['netclass_patterns'].append(dict(netclass='Power',pattern=net))
    pro.write_text(json.dumps(prefs,indent=2)+'\n')
    def factory(fn):return lambda s:fn(Draft(s,refs))
    chap=[(f'{i:02d}_'+tag,title,factory(fn))for i,(tag,title,fn,_)in enumerate(TASKS,1)]
    def lib(key):return local[key]if key in local else sheets.RAW(key)
    # Determine the exact sheet boundary from the pins on that page. Local names never cross it.
    scope=defaultdict(set)
    with patch.object(ed,'library',lib),patch.object(ed.Page,'contents',drawing):
        for i,(f,title,draw)in enumerate(chap):
            page=ed.Page(NAME,f,title,rows,i+2,'/planning','planning')
            draw(page)
            page.route()
            for net in page.nets:scope[net].add(f)
        cross={k for k,v in scope.items()if len(v)>1}
        assert len(scope)==177
        with patch.object(parts,'CROSS',cross),patch.object(ed.Page,'label',sheets.labeled):
            _,pages=ed.build(home,NAME,TITLE,rows,chap,[],title_sheet=cover,descriptions=[p[3]for p in TASKS])
    data={k:v for k,v in rows.items()if not k.startswith('#')}
    assert len(data)==288 and sum(len(p['pins'])for p in data.values())==793
    out=dict(revision='T05-G',hold=True,release=False,hardware_verified=False,order=False,
        operation_authorized=False,components=data,mapping=refs,pages=pages,cross=sorted(cross))
    (home/'identity.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n')
    print('sheets_g.py',len(pages)+1,'sheets',len(cross),'cross-sheet signals',sum(x['wires'] for x in pages),'wires')

if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]).resolve())
