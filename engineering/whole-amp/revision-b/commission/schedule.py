"""Review sequence and coverage for a future signed plan. These are records, never instrument commands."""
import csv
import io
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evidence'
LINES={60:(108,120,132),50:(198,220,235.4,242)}
BASE=[
('Assembly','Acceptance boundary','inspection.html','Match the signed assembly, protective tests, documented defects and independent approval to the inspected unit.'),
('Assembly','Work controls','acceptance.html#hold','Approve personnel, energy isolation, barriers, emergency response, instrumentation and the exact abort criteria.'),
('Setup','Source and load','acceptance.html#equipment','Check the actual source resistance and amplitude at the test load. Record the hot load value and uncertainty.'),
('Setup','Control readings','../../circuit-workflow/mselectronic.html','Record the source and measurement chain before and after. Keep scale, coupling, references and loading fixed.'),
('Setup','Acquisition','../simulation/signal-checks/index.html#bench','Record sample rate, filtering, timing, polarity, bandwidth, voltage limits and channel skew. Repeat at a second rate.'),
('Separate','Loose return transformer','loose.html#rig','Use the disconnected sample only. Record winding marks, resistance intervals, meter burden, Rigol port level, matched probe comparison, loaded ratio, phase and both reference readings.'),
('Separate','Return filter','acceptance.html#return-plan','Keep the winding off the isolated filter. Record divider, reference, load, timing pair and fixed R909. Check drift and both limits. Review J4 at zero offset and both signs. Record both transfer phases, bridge shutdown and both mute releases. Record mono selection, both output powers and the added U6 current with error.'),
('Separate','Relay and reset','control.html','Verify both K3 decay paths, driver temperature, storage, dropout and actual contact times. Record latches, brownout, fresh command and both release orders.'),
('Separate','Logic protection','acceptance.html#control-plan','Review U4 and U5 on separate energy-limited fixtures. Record pilot, clear, request, both Q states, SHDN, latch and restart. Check clamp and breaker delays, shunt current, local and remote rail limits, isolation and total supply current. Separate the raw J4 and monitor branches. Record the two heat sinks and 24 V load.'),
('Separate','Pedal and expression','spring.html','Check open, insertion, bounce, disconnected and ambiguous control states on an isolated control fixture. Keep wet permission independent.'),
('Separate','Stop command','phase.html','Record clocks, supply and detector delays through loss of permission. Include the last valid sample before loss and the first response after it. Check each fault time origin, both mute paths and restart inhibition.'),
('Separate','Mute conduction','mute.html#recording','Record the two receiver voltages, sense currents, timing error and continuous hold interval on a synchronized acquisition.'),
('Separate','Mains selection','harness.html','Verify the two guarded settings, senses, phase, fuse coordination and independent cutoff. Keep abnormal states on a protected model or approved isolated fixture.'),
('Separate','Remaining energy','acceptance.html#bias-plan','Identify each storage branch. Include C29 and C30 with each string open in turn in the model. Separate JP027.1 main bias, JP027.2 grid feed and JP027.3 reserve. Review modeled R40 loss, preamp and screen cutoff, guard release, rebound, low-voltage loss, restart and residual charge.'),
('Separate','Filter and heater','heater.html','Review the two heater references, doubler, precharge contacts, starting load, converter input window, insulation and hot losses.'),
]
PER_LINE=[
('Source','harness.html','Record the actual line, transformer taps, protected source behavior and interlock truth. Hold every unapproved line point.'),
('Cold and warm','aux.html#next','Capture heater, bias and auxiliary buildup, startup inhibition, charging currents, all four input troughs, ripple, isolated bias ramp and permission times.'),
('Idle','socket.html#probe','Record rails, ripple, JP027.2, V5 and V6 pin 5, meter loading and error, both cathodes, both shunts, tube currents, both screen drops, derived dissipation, temperature, noise and primary current.'),
('Rated load','acceptance.html#power','Use the verified hot resistive load. Compare fundamental and total AC power, distortion, currents, rail changes, protection and drift at 1 kHz. Keep reactive load results separate.'),
('Recovery','acceptance.html#exit','Review approved overload records with both winding histories. Include repeated events, recovery, interruption, dropout, restart and discharge. Keep the original timing and control outputs. No destructive fault injection.'),
]
PER_MODE=[
('Input','panel.html','Check the approved magnetic, extended-range and acoustic source cases. Record pickup loading, input noise, headroom and panel leakage.'),
('Clean','main.html','Record gain, polarity, frequency response, control travel, clipping threshold and return to clean operation.'),
('Drive','drive.html','Check the independent drive path, gain, tone, master, end stops, grid recovery and channel change at the same load.'),
('Feedback','copper.html','Verify negative feedback polarity, damping network, stability, oscillation and recovery on each approved load. Separate tap and sense current. Verify R31 and the total R151 path at temperature.'),
('Loop','return.html','Check send, normal contact and loaded return. Fit once at 1 kHz. Record 20 Hz, 1 kHz and 20 kHz response with the wiper fixed.'),
('Wet path','spring.html','Verify the tank markings, isolation, drive current, recovery overload, wet response, noise and full decay. Record a second low-level burst.'),
('Controls','spring.html','Check footswitch and expression separately. Verify heel, toe, panel override, release, return to panel, debounce and default mute.'),
('Events','mute.html','Record command time, physical mute, first and last contact, actual release transient and false commands. Use controlled sources.'),
('Noise','acceptance.html#cabinet','Record hum spectrum, noise floor, input termination, wet level, switch transients and gain controls on both channels.'),
('Soak','acceptance.html#cabinet','Verify covered operation, ambient rise, airflow, connector drop, hot magnetics, component temperatures and recovery against the approved duration and limits.'),
('Playback','speaker-test.html#record','Verify speaker and baffle. Record simultaneous voltage and current with polarity, timing and error bounds. Check tone, feedback, buzz, vibration, tray retention and control access in normal position.'),
]
FINISH=[
('Release','As-built record','inspection.html','Repeat the physical review after repairs. Preserve before and after results, defects, serial numbers and the final configuration.'),
('Release','Evidence','one.html','Collect actual schematics, mechanical dimensions, fitted parts, wiring, calibration, protection settings, any firmware, all costs and signed dispositions.'),
('Release','Owner acceptance','acceptance.html#exit','Collect reviewer and owner decisions separately. Keep every unresolved item visible.'),
]
FIELDS=('serial','revision','approved_method','limit_and_abort','load_and_controls','equipment_and_calibration',
        'actual_supply','ambient_and_time','result_and_units','error_bound','record_reference',
        'defect_and_retest','operator','reviewer','date','disposition')


def rows():
    for stage,label,source,scope in BASE:
        yield stage,'Separate review',label,scope,source
    for freq,lines in LINES.items():
        for v in lines:
            for label,source,scope in PER_LINE:
                yield 'Line study',f'{v} V {freq} Hz',label,scope,source
    for mode in ('120 V 60 Hz','220 V 50 Hz'):
        for label,source,scope in PER_MODE:
            yield 'System',mode,label,scope,source
    for stage,label,source,scope in FINISH:
        yield stage,'Installed unit',label,scope,source


def build():
    output=io.StringIO(newline='')
    w=csv.writer(output,lineterminator='\n')
    w.writerow(['id','stage','configuration','check','scope','source',*FIELDS])
    counts=Counter()
    seen=set()
    for i,row in enumerate(rows(),1):
        assert row[:3] not in seen
        seen.add(row[:3])
        counts[row[0]]+=1
        src,_,anchor=row[-1].partition('#')
        source=ROOT/src
        assert source.is_file(),src
        assert not anchor or 'id="'+anchor+'"' in source.read_text(),row[-1]
        w.writerow([f'C{i:02d}',*row[:-1],'../'+row[-1],*(['']*len(FIELDS))])
    assert len(seen)==75 and counts['Line study']==35 and counts['System']==22
    data=output.getvalue().encode('utf-8-sig')
    info=dict(coverage=counts,checks=len(seen),completed=0,record_sha256=sha256(data).hexdigest(),
        script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),line_points=LINES,
        reference_only=True,commissioning_authorized=False,physical_tests=0)
    return data,(json.dumps(info,indent=2)+'\n').encode()


PREVIOUS_EMPTY='79bbadf9d1cf78642daa2a26f6aeaa2dd6750b6062313141aea618026acec844'


def verify(save):
    data,receipt=build()
    p=E/'commissioning-blank.csv'
    meta=E/'commissioning.json'
    if save and p.exists():
        raw=p.read_bytes()
        if raw!=data and sha256(raw).hexdigest()!=PREVIOUS_EMPTY:
            raise ValueError('Keep modified or populated commissioning sheets intact.')
        if meta.exists():
            existing=json.loads(meta.read_text())
            expected=json.loads(receipt)
            for key in ('script_sha256','record_sha256'):expected[key]=existing.get(key)
            if existing!=expected or existing['record_sha256']!=sha256(raw).hexdigest():
                raise ValueError('Keep the stored evidence. The existing receipt does not describe a blank sheet.')
    if save and not p.exists() and meta.exists():
        raise ValueError('Keep the existing evidence. The matching blank sheet is missing.')
    for path,blob in ((p,data),(meta,receipt)):
        if save:path.write_bytes(blob)
        if path.read_bytes()!=blob:raise ValueError(f'Check the existing record in {path.name}')
    print('Verified 75 blank rows, seven reference line points and both mains modes.')


if __name__=='__main__':
    if sys.argv[1:] not in (['--write'],['--check']): raise SystemExit('Use --write or --check')
    verify(sys.argv[1]=='--write')
