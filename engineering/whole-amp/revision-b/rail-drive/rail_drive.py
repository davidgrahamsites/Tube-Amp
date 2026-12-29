"""Public adapter for sealed B geometry. Consume saved currents, never run the circuit solver."""
from functools import lru_cache
from pathlib import Path
import numpy as np
from ledger import Drive,VHIGH,NAMES,HERE,ROOT,Y,model,first,wires,allocate

read,sha=model.read,model.sha
BOARD=Y.parent/"board/T05_Return.kicad_pcb"
CASES=("bound-low","bound-high")
INPUTS={"fixed":1.35,"increased":1.4175}
CONTACTS={"base":(False,False),"stress":(True,False),"ideal":(True,True)}
CODE=(HERE/"ledger.py",Path(__file__),HERE/"integrate.py",HERE/"pulse_case.py",HERE/"switched.py",
      ROOT/"revision-b/driven/currents.py",ROOT/"revision-b/return-match/tone_hold.py",
      ROOT/"tools/check_return_pedal_pwm.py",ROOT/"revision-b/signal/carrier_meter.py",ROOT/"tools/spice_runtime.py")


def direct_path(endpoint,khz,drive):
    if endpoint not in CASES or khz not in model.FREQUENCIES or drive not in INPUTS:
        raise ValueError((endpoint,khz,drive))
    return HERE/f"pulse-{endpoint}-{drive}-{khz}.json"


@lru_cache(maxsize=1)
def checked():
    baseline=read(model.OUT)
    assert baseline["inputs"]==model.sources() and not baseline["hardware_verified"] and not baseline["release"]
    assert sha(BOARD)==read(Y.parent/"evidence/seal.json")["files"][BOARD.name]
    assert len(baseline["results"])==576
    return baseline


def open_reader(work,thin=True):
    files=checked()["electrical"]
    reader=wires.open_reader(Path(work),thin)
    assert reader.files.items()<=files.items()
    return reader


@lru_cache(maxsize=6)
def _prior(work,endpoint,khz):
    return first.ex.record(Path(work),endpoint,khz)


def _shot(endpoint,khz,drive):
    saved=read(direct_path(endpoint,khz,drive))
    cmd=HERE/f"command-{endpoint}-{drive}.json"
    source=read(cmd)
    assert (saved["case"],saved["carrier_kHz"],saved["drive"])==(endpoint,khz,drive)
    assert saved["rail_V"]==VHIGH and saved["pedal_Vpk"]==INPUTS[drive]
    assert saved["window"]==[14,18] and saved["max_step_ns"]==10 and saved["shot_cycles"]==18
    assert saved["sample_error_V"]<.001 and not saved["release"] and not saved["hardware_verified"]
    assert source["source"]==saved["source"] and saved["fixture"]==source["command"][str(khz)]["deck"]
    assert saved["stamp"]=={p.name:sha(p) for p in (*CODE[2:],cmd)}
    item,=[x for x in read(ROOT/"revision-b/evidence/fitted-switching.json")["cases"]
           if x["key"]==endpoint and x["khz"]==khz]
    assert item["calibration"]["transient"]==saved["source"]
    m=np.asarray(saved["second"])
    r=saved["reading"]
    assert abs(m[5,6]*VHIGH-r["watts"]["output_W"])<1.e-8
    assert abs(r["watts"]["error_W"])<.001
    case=dict(case=endpoint,request=item["request"],fit=item["calibration"],
              cycles=[dict(filter_A=r["watts"]["filter_A"])])
    return Drive(endpoint,khz,VHIGH,INPUTS[drive],"direct",m,case,saved["trace"],r["watts"]["receiving_port_W"])


def drive_case(work,endpoint,khz,drive):
    """Fixed/increased require a direct run. 'scaled' is an explicitly separate assumption."""
    if khz not in model.FREQUENCIES:
        raise ValueError(khz)
    if endpoint=="idle" and drive in ("idle","reference"):
        return Drive(endpoint,khz,15. if drive=="reference" else VHIGH,0.,drive)
    if endpoint not in CASES:
        raise ValueError(endpoint)
    if drive in INPUTS:
        return _shot(endpoint,khz,drive)
    if drive not in ("reference","scaled"):
        raise ValueError(drive)
    m,row,source,watts=_prior(work,endpoint,khz)
    if drive=="reference":
        return Drive(endpoint,khz,15.,1.35,drive,m,row,source,watts)
    # Unchanged duty, all currents proportional, receiving power proportional to V².
    # Keep U1's two no-load currents constant. Scale its excess and the divider current once.
    k=VHIGH/15.
    shape=np.diag([k]*6+[1.])
    iq=first.D["spec"]["U1"]["Iq_uA"][0]*2.e-6
    ia=iq+k*(row["cycles"][0]["filter_A"]-iq)
    trial=dict(row,cycles=[dict(filter_A=ia)])
    return Drive(endpoint,khz,VHIGH,1.4175,drive,shape@m@shape,trial,source,watts*k*k)


def record(work,reader,*,drive,endpoint="bound-low",khz=424,feed="C20",controls="equal",contact="ideal"):
    """Return heat_load.Record. .detail exposes the load ledger and .tiles(reader) the copper."""
    if contact not in CONTACTS or controls not in NAMES or feed not in wires.SOURCES:
        raise ValueError((contact,controls,feed))
    if contact=="ideal" and drive=="reference":
        raise ValueError("15 V reference has only base and stress contacts")
    if not reader.files.items()<=checked()["electrical"].items():
        raise ValueError("Wrong board geometry")
    study=drive_case(work,endpoint,khz,drive)
    stress,ideal=CONTACTS[contact]
    return allocate(reader,study,feed,stress,controls,ideal)


def scenarios(active_only=False):
    for khz in model.FREQUENCIES:
        if not active_only:
            yield "idle",khz,"idle"
        for endpoint in CASES:
            if not active_only:
                yield endpoint,khz,"scaled"
            for drive in INPUTS:
                if direct_path(endpoint,khz,drive).exists():
                    yield endpoint,khz,drive


def sweep(work,reader,*,active_only=False):
    """Iterate available direct shots, or add idle and assumed cases when active_only=False."""
    for endpoint,khz,drive in scenarios(active_only):
        study=drive_case(work,endpoint,khz,drive)
        for stress,ideal in CONTACTS.values():
            for feed in wires.SOURCES:
                for kind in NAMES:
                    yield allocate(reader,study,feed,stress,kind,ideal)
