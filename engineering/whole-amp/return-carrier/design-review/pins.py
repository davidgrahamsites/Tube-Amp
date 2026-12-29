"""Compare the selected loop nets with a fresh read of the four saved native designs."""
from pathlib import Path
import json, hashlib, os, tempfile, subprocess, re, sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
WHOLE = ROOT.parents[1]
AMP = WHOLE/'revision-b-layout/teardrop-review'
K = ROOT.parent/'revision-k'
DRAWINGS = dict(Main=AMP/'main/Main_B', Reverb=AMP/'reverb/Reverb_B',
                Power=AMP/'power/PowerControl_B', Driver=K/'board/T05_Return')
CLI = os.environ.get('KICAD_CLI','/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
EXPECTED = {
 'Main': """JM902 PEDAL_SEND GND PEDAL_NORMAL GND PEDAL_RETURN
JM903 +15V GND -15V
K2 +12V . . PEDAL_SEND . SEL_SEND_CLEAN . SEL_SEND_DIRTY SEL_NORMAL_DIRTY . SEL_NORMAL_CLEAN . PEDAL_NORMAL . . COIL_CH
R100 PEDAL_RETURN GND
R908 PEDAL_RETURN FX_IN
U901 . FX_FB FX_IN -15V . FX_LV_GAIN_OUT +15V
R909 FX_TRIM FX_FB
RV901 FX_TRIM GND GND
R910 FX_FB FX_TAP
R911 FX_TAP FX_LV_GAIN_OUT
JM906 FX_LV_GAIN_OUT GND
JM907 PA_RETURN_TO_MIX GND
JM901 PA_RETURN_TO_MIX GND
JM036 MIX_OUT GND""",
 'Reverb': """JR1 PA_RETURN_TO_MIX GND
JR5 MIX_OUT GND
JR6 +15V GND -15V +12V COIL_REV""",
 'Power': 'J1102 +15V GND -15V',
 'Driver': """J1 FX_LV_GAIN_OUT GND
J2 RAW GND
J3 LO_P LO_N
J4 E_SEND E
J5 Pwire P_SEND
J6 M_SEND Mwire
J7 VP R1_TOP
TP1 EQMID
TP2 EQ_OUT
TP3 GND
TP4 FAULTZ
TP5 SDZ
TP6 MUTE
U1 EQ_OUT EQ_OUT LP_IN GND BIAS5 FB EQMID VA
U2 MODE_BD SDZ FAULTZ GND GND GVDD GVDD GAIN20 GND LINP LINN MUTE GND GND GND . VP VP VP BSNL OUTNL GND OUTPL BSPL
R7 GAIN20 GND
R17 MID_RAW BIAS5
R219 EQMID FB
R220 FB COMP
C148 COMP GND
L1 OUTPL LO_P
L2 OUTNL LO_N
C17 LO_P GND
C18 LO_N GND
C4 SUM_LP EQ_OUT
C5 SUM_LP EQ_OUT
C6 SUM_LP EQ_OUT
C7 LP_IN EQMID
C8 LP_IN EQMID
C9 LP_IN EQMID
K1 LED1 LED2 R1_TOP BIAS_ON
K2 LED2 LED3 ACIN AC_ON
K3 LED3 LED4 PRE_LINP LINP
K4 LED4 LED_RETURN PRE_LINN LINN"""}
EXACT = {
 'Main':dict(R100='1M',R908='1k',R909='5.76k',RV901='5k',R910='18.2k',R911='20.0k',U901='OPA134PA'),
 'Driver':dict(U1='TLV9152IDR',U2='TPA3128D2DAPR',R7='5.6k',R17='10k',R219='10',R220='267',C148='2.2n',
               C4='1n',C5='180p',C6='FIT Cf',C7='680p',C8='56p',C9='FIT Cg',L1='6.5u',L2='6.5u',C17='680n',C18='680n')
}
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def pcb_pins(p):
    vals,pins={},{}
    for item in p.read_text().split('\n\t(footprint ')[1:]:
        r,v=re.findall(r'\(property "(?:Reference|Value)" "([^"]+)"',item)[:2]
        vals[r]=v
        for block in item.split('(pad "')[1:]:
            hit=re.search(r'^([^"]+)".*?\(net (?:\d+ )?"([^"]+)"',block,re.S)
            if hit:
                key=r+'.'+hit[1]
                assert key not in pins or pins[key]==hit[2],key
                pins[key]=hit[2]
    return vals,pins

def check(name,path,folder):
    sch=path.with_suffix('.kicad_sch')
    board=path.with_suffix('.kicad_pcb')
    xml=folder/(name+'.xml')
    subprocess.run([CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(sch)],check=True,capture_output=True)
    root=ET.parse(xml)
    parts={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    signals={n.get('ref')+'.'+n.get('pin'):net.get('name') for net in root.findall('./nets/net') for n in net.findall('node')}
    vals,pins=pcb_pins(board)
    selected={}
    for item in EXPECTED[name].splitlines():
        r,*nn=item.split()
        assert parts[r]==vals[r]==EXACT.get(name,{}).get(r,vals[r]),(name,r,parts[r],vals[r])
        for i,terminal in enumerate(nn,1):
            if terminal=='.':continue
            key=f'{r}.{i}'
            assert signals[key]==pins[key] and pins[key].split('/')[-1]==terminal,(name,key,signals[key],pins[key],terminal)
            selected[key]=dict(circuit_net=signals[key],value=parts[r])
    print(name,len(selected),'pin checks')
    return dict(pins=selected,board=digest(board),sheets={p.name:digest(p) for p in sorted(sch.parent.glob('*.kicad_sch'))})

def run():
    version = subprocess.check_output([CLI,'version'],text=True).strip()
    with tempfile.TemporaryDirectory(prefix='T05_review_') as base:
        blocks={name:check(name,path,Path(base)) for name,path in DRAWINGS.items()}
    return dict(native=blocks,version=version,script=digest(Path(__file__)),hardware_verified=False,release=False)

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    data=run()
    out=ROOT/'evidence/pins.json'
    if sys.argv[1]=='--save':
        out.write_text(json.dumps(data,indent=1,ensure_ascii=False)+'\n')
    else:assert data==json.loads(out.read_text())

