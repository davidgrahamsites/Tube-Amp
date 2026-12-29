"""Case identification. Dimensions are millimeters. The material selection stays with the electrical owner."""
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
DATA=BASE/'evidence'
PRODUCT=BASE/'offboard'
DRAW=BASE/'drawings'
PRESENT=BASE.parents[1]/'mechanical/compact'
def inch(*values):return [round(t*25.4,5)for t in values]
def device(id,ref,part,role,form,source,nominal,notes,**other):
    return dict(key=id,uses=ref.split(),name=part,role=role,style=form,drawing=source,nominal=nominal,
                note=notes,step=id+'.step',**other)
def magnets():
    limits=inch(.063,.125,.063)
    a=inch(3.75,4.436,4.56);b=inch(2.5,3.185,3.06)
    notes='Compare the four foot centers with the drawing. The bells, laminations, bolt heads and labels show an approximate profile. Wires are omitted.'
    return [
        device('T1','T1','Hammond 372JX','Power transformer','ei','372JX',a,notes,mount=inch(3.,3.313),slot=inch(.203,.375),upper=[round(x+t,5)for x,t in zip(a,limits)],datum='Sole of the feet'),
        device('OT','OT','Hammond 1650HA','Output transformer','ei','1650HA',inch(3.125,3.95,3.825),'Use the nominal outline and hole pitch. Slot widths and bolt heads are schematic. Confirm actual slot and lead exits.',mount=inch(2.5,2.657),slot=[5.2,9.52],page=4,datum='Sole of the feet'),
        device('L1','L1','Hammond 193D','8 H choke candidate','ei','193D',b,'Use for size comparison only. The drawing gives 77.05 ohms at 20 °C with 15% tolerance. Verify winding loss and insulation. '+notes,mount=inch(2,2.188),slot=inch(.203,.375),upper=[round(x+t,5)for x,t in zip(b,limits)],datum='Sole of the feet'),
        device('AUX','AUX','Triad VPT30-3330','Auxiliary transformer','toroid','vpt',[88,88,54],'The wrapped coil may reach 51 mm. The drawing adds 3 mm for mounting. The center is at least 26 mm across. Pads and plate are schematic. Check the actual clamp and bolt.',basis='Limit',datum='Bottom pad'),
        device('MATR0206','FX','Mable MATR0206','Effects transformer study','open_ei','fxmodel',[76.2,35,63.5],
            'The catalog label suggests EI76 × 35. The two photos show five tabs and three tabs. The bracket, wrap and tab spacing are estimates. The feet have no drill pattern. Keep the 80 × 63 × 68 mm reservation separate.',
            basis='Photo study',datum='Trial foot plane',more=['fxcore','fxcatalog','fxprimary','fxsecondary'],frame='FX'),
        device('FX','FX','Mable space reservation','Reserved space only','reservation','mable',[80,63,68],'The wire frame marks reserved cabinet space. The measured turns ratio supplies no case dimensions. Check the actual body, terminals and feet.',basis='Space only',datum='Reservation floor')]
def supply():
    return [
        device('CONV','Converter','Traco Power THM 15-2412WI','Floating heater supply study','thm','THM',[40.6,25.4,10.2],
            'Five leads extend 5.6 mm below the case. The February 7, 2024 drawing shows no sixth pin on this option. Confirm the exact variant and pin numbering. No land pattern or thermal approval.',
            basis='Drawing outline',datum='Case base',page=5,upper=[41.1,25.9,16.8]),
        device('LRS','LRS','MEAN WELL LRS-75-24','Control supply','lrs','lrs',[99,97,30],'Case 240A has a 45.5 mm bottom row from the shown wall. The bottom pitch is 55 mm. Only the shown wall has the 74 mm side pattern in this model. The lid perforations, terminals and internals are illustrative. Protect the terminal side separately.',page=4,upper=[100,98,31],datum='Bottom face'),
        device('C1','c1 c2','ALS31A473KE040','Auxiliary reservoirs','stud','als',[51,51,86.5],'Allow 52 mm diameter, 87.5 mm above the base and a separate M12 × 16 stud. Terminal pitch is 22.2 mm. Keep space for the lugs, insulation, vent and tools.',upper=[52,52,87.5],datum='Base shoulder',extension=16),
        device('HD','hd1 hd2','LGY1C473MELC45','Heater doubler cans','snap','lgy',[35,35,45],'Allow 36.5 mm diameter and 47 mm length. The formed snap tabs use a 10 mm spacing and about 4 mm extra length. Confirm terminal support and pressure vent access.',upper=[36.5,36.5,47],datum='Closed end',extension=4),
        device('C151','C151','R76MR42204040J','Output network capacitor','r76','R76',[32,18,33],'Use 27.5 mm lead pitch. The STEP includes two 30 mm leads as supplied. The cabinet volume assumes a mounted part. The lead allowance and mechanical support remain open.',upper=[32.3,18.2,33.1],datum='Lower face of case',extension=30),
        device('KCH','KCH1 KCH2 KCH3','Pickering 67-1-A-12/4D','Charge relay','relay','pick',[58.4,12.6,14.5],'The series drawing gives a 3.2 mm lead allowance. Verify pin sequence, option and support on the actual relay before a footprint change. Check the switching duty separately.',page=4,datum='Base of housing',extension=3.2),
        device('TR100','R151 RH1 RH2 RH3 RH4 RH5','Viking TR100','Output load and charge resistor bodies','tr100','tr100',[15.75,5.05,20.695],'One body covers several proposed resistance values. R151 uses TR100FBE4R70. Do not infer a pulse or power rating. Check tab insulation and thermal contact.',page=2,datum='Bottom of molding',upper=[16.01,5.21,20.95],extension=15.75),
        device('R234','R234','Viking TR35FDE2R70','Dump resistor','tr35','tr35',[10.46,4.8,15.5],'The model uses the reviewed case limits. Confirm the lead form, mounting bore and heat sink interface.',datum='Bottom of molding',extension=14.3,basis='Limit'),
        device('R605','R605','Vishay CPF3220R00FKEE6','External reverb resistor','cpf','cpf',[16.51,4.951,.81,10],'Body and end caps use the maximum envelope. Ten millimeters per end illustrate the lead direction. Confirm the actual cut, landing, heat and support.',page=2,basis='Limit',datum='First body end'),
        device('GRID','R36 R37','MFR50SFTE52-1K5','Grid resistors','mfr','mfr',[6.3,2.4,.55,7],'Use a 6.3 mm body study. The straight lead stubs are illustrative. Locate the parts at the tube ends. Confirm the selected package and local insulation.',basis='Family',datum='First body end')]
def inventory():
    import originals,tubes,controls,acoustic,mates,pilots,screen,driver_trials,switches,retainer
    entries=magnets()+supply()+switches.schedule(device)+pilots.schedule(device)+screen.schedule(device)+tubes.schedule(device)+retainer.schedule(device)+controls.schedule(device)+acoustic.schedule(device)+driver_trials.schedule(device)+mates.schedule(device)+originals.schedule(device)
    assert len({x['key']for x in entries})==len(entries)
    return {x['key']:x for x in entries}
