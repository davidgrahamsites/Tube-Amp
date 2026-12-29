"""Read B1 and B1-T only. Match the named interfaces to the physical pad data."""
import hashlib, json, re, csv
from pathlib import Path
HERE = Path(__file__).resolve().parent
TOP = HERE.parents[1]
E = TOP/'revision-b/evidence'
AC = HERE.parent/'playing-level/sample-fit/evidence'
def read(path):
    return json.loads(path.read_bytes())
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

PADS = """
U900 OPA2134PA CLN_BUF CLN_BUF CLN_IN -15V DRT_IN DRT_BUF DRT_BUF +15V
R901 3.3M CLEAN_OUT CLN_DIV_N1
R902 3.3M CLN_DIV_N1 CLN_DIV_N2
R903 3.3M CLN_DIV_N2 CLN_TAP
R904 221k CLN_TAP GND
R905 221k CLN_TAP GND
C905 100n CLN_TAP CLN_IN
R906 1.18M CLN_IN GND
R913 3.3M DIRTY_OUT DRT_DIV_N1
R914 3.3M DRT_DIV_N1 DRT_DIV_N2
R915 3.3M DRT_DIV_N2 DRT_TAP
R916 221k DRT_TAP GND
R917 221k DRT_TAP GND
C906 100n DRT_TAP DRT_IN
R918 1.18M DRT_IN GND
R907 100 CLN_BUF SEL_SEND_CLEAN
R912 100 CLN_BUF SEL_NORMAL_CLEAN
R919 100 DRT_BUF SEL_SEND_DIRTY
R952 100 DRT_BUF SEL_NORMAL_DIRTY
JM902 B5B-XH-A PEDAL_SEND GND PEDAL_NORMAL GND PEDAL_RETURN
R100 1M PEDAL_RETURN GND
R908 1k PEDAL_RETURN FX_IN
R909 5.76k FX_TRIM FX_FB
RV901 5k FX_TRIM GND GND
R910 18.2k FX_FB FX_TAP
R911 20.0k FX_TAP FX_LV_GAIN_OUT
JM906 Filter_input FX_LV_GAIN_OUT GND
JM907 Dry_return PA_RETURN_TO_MIX GND
JM901 1766770 PA_RETURN_TO_MIX GND
JR1 1766770 PA_RETURN_TO_MIX GND
R612 100k PA_RETURN_TO_MIX MIX_OUT
R618 1M WET_AC MIX_OUT
C601 100n PA_RETURN_TO_MIX IN_AC
R601 1.37M IN_AC SEND_IN
R602 100k SEND_IN GND
U10 OPA2134PA SEND_BUF SEND_BUF SEND_IN -15V SEND_W DRV_FB DRIVER +15V
C602 22n SEND_BUF SEND_TOP
RV601 100k_SEND_trim SEND_TOP SEND_W GND
R603 10k DRV_FB DRIVE_REF
R604 10k DRIVER DRV_FB
R605 220 DRIVER DRIVE_CAP
C603 2.2u DRIVE_CAP TANK_IN
JR2 JR2_harness TANK_IN DRIVE_REF
"""
def board(folder):
    hashes, components = {}, {}
    for stem in ('main/Main_B', 'reverb/Reverb_B'):
        p = TOP/'revision-b-layout'/folder/(stem+'.kicad_pcb')
        hashes[str(p.relative_to(TOP))]=digest(p)
        for block in p.read_text().split('\n\t(footprint ')[1:]:
            ref, val = re.findall(r'\(property "(?:Reference|Value)" "([^"]+)"',block)[:2]
            nets={}
            for line in block.split('\n\t\t(pad ')[1:]:
                num = line.split('"')[1]
                net = re.search(r'\(net (?:\d+ )?"([^"]+)"',line.split('\n\t\t)')[0])
                if net and num.isdigit():
                    nets[int(num)]=net[1]
            components[ref]=(val,nets)
    for row in PADS.strip().splitlines():
        ref,value,*pins=row.split()
        assert components[ref]==(value.replace('_',' '),dict(enumerate(pins,1))), (ref,components.get(ref))
    extra={
        'K2':('G5V-2-H1 DC12',{1:'+12V',4:'PEDAL_SEND',6:'SEL_SEND_CLEAN',8:'SEL_SEND_DIRTY',9:'SEL_NORMAL_DIRTY',11:'SEL_NORMAL_CLEAN',13:'PEDAL_NORMAL',16:'COIL_CH'}),
        'K3':('G5V-2-H1 DC12',{4:'WET_MUTE',6:'GND',11:'GND',13:'WET_AC'}),
        'U901':('OPA134PA',{2:'FX_FB',3:'FX_IN',4:'-15V',6:'FX_LV_GAIN_OUT',7:'+15V'}),
        'JM036':('1766783',{1:'MIX_OUT',2:'GND'}),'JR5':('1766783',{1:'MIX_OUT',2:'GND'})}
    for ref,(val,pins) in extra.items():
        assert components[ref][0]==val and pins.items()<=components[ref][1].items(),ref
    return hashes, len(extra)+len(PADS.strip().splitlines())

def receipts():
    p=E/'one-positions.csv'
    with p.open() as fh:
        parts={row['ref']:row['proposed_part'] for row in csv.DictReader(fh)}
    assert parts['J3']=='CL1130A' and parts['J4']=='CL1160A'
    sources={str(p.relative_to(TOP)):digest(p)}
    for folder in ('cad','teardrop-review'):
        boards,count=board(folder)
        sources.update(boards)
    transfer=read(E/'jack-decision.json')
    assert not transfer['release'] and not transfer['automatic_playback']
    for f,sha in transfer['hashes'].items():
        path=E/f if f.endswith('json') else E.parent/'signal'/f
        assert digest(path)==sha,f
    source=read(E/'jack.json')
    peaks={row['event']:row['ranges']['all']['speaker_V'] for row in source['rows']
           if row['mode']=='both receivers' and row['dc_mV_or_burst_mV']==10 and row['step']==.5}
    assert set(peaks)==set(('insert','remove','overlap','bounce','power_loss','short'))
    assert min(peaks.values())>20
    assert transfer['burst_without_mute_V']>1 and transfer['burst_muted_V']<1e-5
    assert transfer['late_600ms_V']>.8
    return dict(sources=sources,positions_per_pair=count,jack_source_sha256=digest(E/'jack-decision.json'),
                early_release_speaker_V=peaks, automatic_play=False)

if __name__=='__main__':
    print(receipts())

