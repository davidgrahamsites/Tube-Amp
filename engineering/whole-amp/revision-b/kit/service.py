"""Keep every service interface separate from the device it supports."""
from inventory import demand

DIP8 = set("U900 U901 U10 U11 U12 U631".split())
DIP14 = {"U1","U2"}
HOLD = {
    "U3": "Key the reset adapter. Clear C321. Verify rail and sense pin opens on removal.",
    "U4": "Use a keyed seven-lead carrier with independent clamping. Measure SET error, ground loss, hot drop and transient stability.",
    "U5": "Use three removable contacts and a separate clamp. Check tab insulation, current and the L78 pin order.",
    "U6": "Use a keyed seven-lead carrier. Verify its voltage setting, clamp and output bypass at the regulator.",
    "U7": "Check the TI LM7915CT/NOPB pin order and all three contacts. Isolate the negative input tab. Prevent interchange with U5.",
    "U210": "Keep the exposed thermal pad on a removable carrier. Check four-wire drop, heat, trip latency, pad return and output capacitance.",
    "U211": "Key a local comparator adapter. Bound added input leakage and delay before the cutoff.",
    "U212": "Keep the reference and bypass on a local adapter. Measure threshold drift, contact offset and open-contact behavior.",
    "U301": "Check pin 3, bypass impedance and default logic with the channel adapter absent.",
    "U302": "Verify the mute command and safe state with the reverb adapter absent. Check supply bypass at the pins.",
    "U630": "Use a keyed amplifier adapter. Check bias current, wet leakage, hum and oscillation at the cell.",
    "U632": "Keep the pulse input and return together. Check feedthrough, dry default and both rails during insertion faults.",
    "U633": "Check release timing, off leakage and charge injection with the second switch on the removable interface."}
EXTRA = {
    "Return filter": ("TLV9152IDR", "Measure phase margin at the filter pins. Verify timing-node capacitance with the adapter."),
    "Return bridge": ("TPA3128D2DAPR", "Keep the thermal pad and switching loop on a replaceable module. Check heat, interference and protection response."),
    "Pedal source": ("TLV9061", "Check ring short current and buffer stability on a keyed local module."),
    "Pedal input": ("TMUX1511", "Check powered-off isolation, connector leakage and switch voltage."),
    "Pedal reader": ("ATtiny1616", "Check brownout, converter acquisition, dry default and watchdog on a keyed reader.")}


def service(parts):
    devices = {r["ref"]:r["mpn"] for r in parts if r["ref"].startswith("U")}
    assert len(devices)==21 and set(devices)==DIP8|DIP14|set(HOLD)
    uses, checks = [], []
    def row(ref, device, socket, count, how, source):
        checks.append(dict(ref=ref, device=device, count=count, candidate_socket=socket,
                           check=how, source=source, exception_granted=False, qualified=False, approved=0))
        if socket:
            uses.append(demand("Sockets", ref, socket, count, device, how, source))
    for ref, device in devices.items():
        if ref in DIP8|DIP14:
            n = 8 if ref in DIP8 else 14
            sock = "1-2199298-2" if n==8 else "1-2199298-3"
            action = "Check lead section, pitch, orientation, retention, bypass and service height."
            if ref in {"U901","U631"}:
                action = "Replace the generic package study only after checking the actual TE body. "+action
            row(ref, device, sock, 1, action, "../../component-selection/socketing/prototype-socket-orders.json")
        else:
            row(ref, device, "", 1, HOLD[ref], "power.html" if ref not in ("U630","U632","U633") else "spring.html")
    for name,(device,how) in EXTRA.items():
        row(name, device, "", 1, how, "return.html" if name.startswith("Return") else "spring.html")
    for i in range(1,7):
        name, sock = ("12AX7", "VTB9-ST-2") if i<=4 else ("EL34", "VTB8-ST")
        row("V"+str(i), name, sock, 1, "Check body, pins, voltage, heat, retention and removal clearance.",
            "../../component-selection/current-build/chassis-tube-offers.json")
    assert len(uses)==14 and len(checks)==32
    return uses, checks
