"""Assemble the PowerControl development drawing. The interface sheets are separate from hardware selection."""
from drafting import build
from library_links import attach
from pc_contract import circuit
from archive import heading
import pc_voltage as v
import pc_audio as a
import pc_clamp as p
import pc_switches as s


def mounts(s):
    heading(s,14,27,'Six supports    /    Do not infer a connection to common')
    for i in range(6):
        x,y=42+68*(i%3),47+36*(i//3)
        s.part('H'+str(i+1),x,y,legend=(x,y+8,''))
    s.text(14,112,'[HOLD] These are the six mounting features of the reference board.')
    s.text(14,120,'Check H1, H4, H5 and H6 with the actual driver, extension, fastener and insulating stack.')
    s.text(14,128,'No hole location or tool path is approved by this drawing.')


def draw(folder,target):
    chapters=[
        ("01_rectifier","High voltage rectifier",v.rectifier,"Trace both rectifier legs through the external soft start."),
        ("02_bank","Reservoir and choke return",v.banks,"Check both 56 uF cans across the full rail."),
        ("03_rails","Screen and preamp filters",v.filters,"Use the protected series feed. Leave R35 out."),
        ("04_monitor","Restart sensing",v.pickup,"Sample six nodes independently on each lane."),
        ("05_bias","Negative bias adjustment",v.bias,"Trace both bias capacitors to common."),
        ("06_reserve","Grid bias reserve",v.reserve,"Separate the startup source and the grid hold."),
        ("07_heaters","Preamp heater reference",v.heater,"Check both six-string arms. Keep the output pair separate."),
        ("08_auxiliary","Auxiliary bridge",a.bridge,"Trace charge leads and delivery leads separately."),
        ("09_twelve","12 V cutoff and feed",a.feed,"Check both external cutoffs and series resistors."),
        ("10_control","12 V regulator",a.control,"Verify the current limit and independent shutdown."),
        ("11_positive","Positive audio supply",a.positive,"Use the seven-lead T7 regulator and local bypass."),
        ("12_negative","Negative audio supply",a.negative,"Check the live tab and reverse discharge path."),
        ("13_breaker","Logic breaker",p.breaker,"Keep RTN separate from circuit common."),
        ("14_logic","5 V regulator and filter",p.logic,"Check both local diodes and the filtered taps."),
        ("15_overvoltage","Logic overvoltage",p.detector,"Check the reference and latched feedback."),
        ("16_dump","Logic trip outputs",p.outputs,"Check the shunt and cutoff timing separately."),
        ("17_buttons","Panel and pedal inputs",s.buttons,"Check the two switch pairs and their clamps."),
        ("18_reset","Supervisor and clear",s.reset,"Check both thresholds and the manual reset."),
        ("19_latches","Command latches",s.flips,"Test the two clocks and the shared clear."),
        ("20_supplies","Logic bypass",s.supplies,"Inspect each socket and unused gate."),
        ("21_inhibit","Relay permission",s.drivers,"Remove permission before the rail falls."),
        ("22_channel","Channel relay drive",s.channel,"Trace Q1 to both Main relays."),
        ("23_reverb","Reverb relay drive",s.reverb,"Compare both K3 discharge branches."),
        ('24_mounts','Mechanical support',mounts,'Check all six nonconductive holes and tool paths.')]
    c=circuit(folder)
    notes=['Circuit study only. Do not order, build or power. The original board is incompatible.',
           'External protection, startup supplies and assertion timing remain separate. The interface symbols are not plugs.',
           'JP020 to JP027 and JC031 to JC034 identify functions only. Keep PCB layout paused.']
    assert len(chapters)==24
    source,pages=build(target,'PowerControl_B','PowerControl   /   Development',c.parts,[r[:3] for r in chapters],notes,
             descriptions=[r[-1] for r in chapters])
    attach(source.parent)
    return source,pages
