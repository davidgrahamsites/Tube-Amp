"""Project-owned drawing sources used to orient a reader at a journal checkpoint."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
JOURNAL = ROOT / "docs/design-journal"
FIGURES = JOURNAL / "figures"
A = "engineering/whole-amp/"
REVIEW = A + "three-board-layout/review/"
ORIGINAL = "engineering/updated-schematic/validation/Renegade_220V_Reverb.pdf"
CONTROL = REVIEW + "Renegade-PowerControl-schematics.pdf"
MAIN = REVIEW + "main-effects-loop.pdf"
# Captions say which revision or interface the figure actually depicts.
SHEETS = {
    "return-cell": (
        MAIN,
        3,
        "Saved Main schematic of the PA340 return gain cell. Follow the input, feedback loop and high-voltage output.",
    ),
    "jack-sheet": (
        MAIN,
        1,
        "Saved pedal-loop drawing. The send and its internal normal feed are at the top, with the switched return socket at the right.",
    ),
    "contacts": (
        MAIN,
        4,
        "Saved Main return-contact sheet. These are the connections at which protection must interrupt or restore the audio.",
    ),
    "receiver-ports": (
        MAIN,
        2,
        "Saved Main harness drawing. The return and supply connections cross the board boundary here.",
    ),
    "heater-baseline-09": (
        ORIGINAL,
        9,
        "Baseline schematic of bias and heater reference. The original drawing identifies the voltage-reference connections.",
    ),
    "heater-baseline-10": (
        ORIGINAL,
        10,
        "Baseline schematic of the heater pair, earth and chassis connections.",
    ),
    "clean": (
        ORIGINAL,
        2,
        "Clean tube preamp in the 220 V schematic reference. The tube grid, cathode and plate show where input level, bias and signal gain are established.",
    ),
    "drive": (
        ORIGINAL,
        3,
        "Drive-channel tube stages in the 220 V schematic reference. Follow the signal between stages and their high-voltage feeds.",
    ),
    "drive-tone": (
        ORIGINAL,
        4,
        "Drive-channel cathode follower and tone controls in the 220 V schematic reference. Trace the coupling capacitors C15, C16 and C17 from the tube stage toward the panel controls.",
    ),
    "power-tubes": (
        ORIGINAL,
        6,
        "Phase splitter and EL34 output pair in the 220 V schematic reference. The output-tube grids, cathodes and screens are the circuit interfaces discussed here.",
    ),
    "output-taps": (
        ORIGINAL,
        7,
        "Output-transformer and speaker connections in the schematic reference. The secondary taps share a common winding and connect to the speaker selector.",
    ),
    "tube-power": (
        CONTROL,
        10,
        "Saved Power and Control sheet for the high-voltage rectifier, reservoir and filter. It identifies the winding and charging path involved in the study.",
    ),
    "heater": (
        CONTROL,
        11,
        "Saved heater and reference sheet. The heater pair supplies the filaments while the reference network sets their voltage relative to the cathodes.",
    ),
    "preamp-feed": (
        CONTROL,
        12,
        "Saved preamp and reservoir terminal sheet. These are the physical supply connections that the regulator and its protection must serve.",
    ),
    "transformer-ports": (
        CONTROL,
        13,
        "Saved transformer and supply terminal drawing. Follow the wiring interface between the power transformer, rectifier and returns.",
    ),
    "low-supply": (
        CONTROL,
        14,
        "Saved positive supply-feed and decoupling sheet. Voltage lost in this feed reduces the supply available to the audio and control circuits.",
    ),
    "aux-rect": (
        CONTROL,
        4,
        "Saved auxiliary rectifier sheet. Follow the transformer leads, rectifier and reservoir connections that carry charging current.",
    ),
    "negative": (
        CONTROL,
        5,
        "Saved negative audio-supply sheet. Its regulator and return establish the low-voltage rail used by the audio circuitry.",
    ),
    "logic-5v": (
        CONTROL,
        6,
        "Saved 5 V control-supply drawing. This is the supply interface for the logic that grants or removes permission to play.",
    ),
    "grid-bias": (
        CONTROL,
        7,
        "Saved output-grid bias supply drawing. Bias at the power-tube grids sets the operating current of the EL34 pair.",
    ),
    "relay": (
        CONTROL,
        8,
        "Saved relay-current-source schematic. The coil feed and return determine whether the contacts can pick up and release on command.",
    ),
    "switches": (
        CONTROL,
        2,
        "Saved control-input schematic. The switch and footswitch signals pass through the input conditioning before reaching the logic.",
    ),
    "latches": (
        CONTROL,
        3,
        "Saved latch and relay-driver sheet. Trace the command from the logic output through the transistor to the coil.",
    ),
    "reverb-path": (
        ORIGINAL,
        11,
        "Historical spring-reverb and mixer drawing. It locates the dry and spring branches in the signal path. The linked entry identifies its tested driver revision.",
    ),
}
SPECIAL = {
    510: ("expression-pedal-path", "Current low-voltage wet-command path. JR4’s retired audio-wiper harness is not shown or assigned here.", "engineering/component-selection/current-build/panel-board-connectors.json"),
    500: ("powered-winding-load", "Powered loose-transformer mixer load: two 100 kΩ resistors and one 2.7 nF capacitor are placed across the selected winding. Remove the separate 49.9 kΩ / 50 V low-level load before applying full drive.", "engineering/component-selection/current-build/powered-load-capacitor.json"),
    497: ("clean-tone-feed-protection", "Proposed 680 nF series barrier and 10 MΩ return for the clean tone-feed trial; the Main board is unchanged.", "engineering/whole-amp/harness-integration/results/clean-tone-feed.json"),
    496: ("mable-filter-bench-hookup", "Standalone TLV9152 filter measurement points and a separate optional half-level divider for a borrowed higher-gain TI EVM.", "engineering/whole-amp/simulation/one-stage-filter-bench.json"),
    489: ("aux-bank-harness", "Separate PowerControl board interfaces to the remote capacitor bank: JC021 carries transformer and rectifier charge connections plus the positive U4 feed; JC022 carries midpoint ground and the negative U7 feed. JC021 is a bench sample pending pulse checks; JC022 is the prototype-order connector set.", "engineering/component-selection/current-build/aux-bank-connector-parts.json"),
    488: ("main-bare-solder-lands", "Main board wire lands are plated holes, not connector orders. JM031 and JM044 are the two ends of one insulated CLEAN_OUT jumper; JM032’s physical ground endpoint remains unresolved. Four multiway connectors are on the board and purchase register; JM904/JM905 are schematic-only.", "engineering/component-selection/current-build/main-bare-solder-lands.json"),
    487: ("interboard-audio-harness", "Two detachable audio leads connect Main JM901 to Reverb JR1 and Reverb JR5 to Main JM036. The separate C603 spring-drive capacitor is not part of either cable; JM036/JR5 pin 3 is unwired.", "engineering/component-selection/current-build/panel-board-connectors.json"),
    486: ("return-mute-bench-interface", "Each effects-return mute branch has its own isolated feed, driver and return. Measure the two branch voltages and currents separately on one timebase; witness limits require forced PLAY/MUTE calibration.", "engineering/whole-amp/aux-supply/results/return-mute-bench-interface.json"),
    470: ("normalled-return-completion", "The 10 kΩ recorder load lowers the modeled SEND voltage by 0.0865 dB; the high-gain speaker change is below the run-to-run numerical difference.", "engineering/whole-amp/simulation/normalled-return-completion.json"),
    469: ("return-winding-power-bounds", "Synthetic power intervals show when small transformer loss is visible above stated measurement error. They are not physical winding measurements.", "engineering/whole-amp/simulation/return-winding-power-checks.json"),
    468: ("r220k-reservoir", "Frozen PowerControl sheet. R501 is across C29 and R502 across C30; both paths bleed one plate-bank capacitor after power is removed.", "engineering/component-selection/current-build/r220k-evidence.json"),
    467: ("return-winding-offset", "Modeled gain change from adding an effective series capacitor to the effects-return transformer; the curves are relative to a direct connection and are not hardware measurements.", "engineering/whole-amp/simulation/return-winding-offset.json"),
    466: ("cb466-leads", "Trial-form drawing and body-clearance comparison for the Dersonic and KEMET 470 pF options; it is not an approved production forming method.", "engineering/component-selection/picofarad-caps/cb466-fit.json"),
    465: ("c214-output-decoupling", "C213 remains in parallel with the selected C214 prototype part at U7 negative output; this connection map is not a board layout or measured ripple.", "engineering/component-selection/current-build/c214-evidence.json"),
    464: ("reverb-layout", "Reverb board placement around R601; the drawing shows pad and nearby copper geometry, not a finished-part fit test.", "engineering/component-selection/evidence/r601-current-rating.json"),
    463: ("picofarad-capacitor-nodes", "Four capacitor pin pairs in the active Main circuit. The drawing maps measurement nodes and omits surrounding circuitry.", "engineering/component-selection/picofarad-caps/audio-voltage.json"),
    455: ("return-bridge-gain-trim", "Proposed bridge gain trim for the 1 kHz effects-return level. It is not an adopted circuit.", "engineering/whole-amp/simulation/return-bridge-gain-trim.json"),
    456: ("speaker-selector-wiring", "Candidate S3 lug map selects 4/8/16 ohm taps for J5 while R31 feedback stays fixed at 4 ohms.", "engineering/whole-amp/simulation/speaker-selector-candidate.json"),
    457: ("pedal-header-land-options", "Current and proposed plated holes for the four JST pedal connector pins; proposed lands preserve modeled outer-copper clearance.", "engineering/whole-amp/three-board-layout/review/pedal-header-lands.json"),
    462: ("return-winding-grounded-shunt", "The loose effects-return transformer is driven from an isolated source. Both grounded scope clips meet at source return, and the black-lead shunt measures total low-winding current.", "engineering/whole-amp/simulation/return-winding-shunt-checks.json"),
    453: ("speaker-adapter-outline", "Illustrative rear-mounted 6 mm adapter around the candidate 8 Ω speaker. Dimensions and square geometry remain unverified.", "engineering/whole-amp/mechanical/review/speaker-adapter-fit.html"),
    454: ("return-winding-ratio", "Two isolated voltage channels measure both windings simultaneously for the reverse-driven effects-transformer ratio.", "engineering/whole-amp/simulation/return-winding-ratio-checks.json"),
    450: ("expression-pedal-path", "The expression pedal replaces the reverb knob. Its low-voltage command controls wet gain while dry stays constant.", "engineering/whole-amp/expression-control/results/pedal-port-validation.json"),
    449: ("return-direct-isolation", "Existing direct PA340 input and rail comparison for context only; this drawing does not show the CB-449 hold-up parts.", "engineering/whole-amp/simulation/return-direct-isolation.json"),
    447: ("instrument-input-and-k3", "J4 feeds dry and spring branches. With reverb off, both K3 wet shunts close to ground while the dry resistor path stays connected.", "engineering/whole-amp/simulation/return-swing-review.html"),
    448: ("instrument-family-signal-chain", "Electric guitar, acoustic guitar and bass pickup sources enter J1 and travel through the effects return, amplifier and matched speaker load.", "engineering/whole-amp/simulation/instrument-pickup-power.html"),
    443: (
        "effects-return-gain-path",
        "Original full-level pedal path and separate lower-level source trials through dry/spring branches, mixer, V4 and output stage; the lower route shows the 12:1 split and ideal post-mix gain trial.",
        "engineering/whole-amp/simulation/return-gain-distribution.json",
    ),
    442: (
        "return-equalizer-parts",
        "The J4 pedal signal passes through the same two-stage return equalizer before the bridge and transformer. This topology drawing retains the 91 pF label from an earlier trial; CB-442 fitted values are listed in its receipt.",
        "engineering/whole-amp/tools/check_return_filter_redesign.py",
    ),
    441: (
        "return-equalizer-parts",
        "The pedal signal at J4 passes through a two-stage equalizer and bridge before it reaches the effects-return receiver. The lower view shows EQ1 with the 91 pF trial capacitor highlighted; this is a model drawing, not a board schematic.",
        "engineering/whole-amp/tools/check_return_equalizer.py",
    ),
    440: (
        "residual-monitor",
        "Two pickups at each labeled node measure the main bank, midpoint, raw screen and limited screen supplies. The inset shows the resistive load of one proposed pickup.",
        "engineering/whole-amp/simulation/residual-monitor.json",
    ),
    439: (
        "independent-grid-bias",
        "Proposed EL34 startup supply. The upper circuit shows the original one-junction trial. The lower detail shows the two-junction alternative at the same divider and grid terminals.",
        "engineering/whole-amp/simulation/independent-bias-isolation.json",
    ),
    438: (
        "bias-reserve-proof",
        "Proposed test load at the reserve capacitor. The four blue taps measure the original bias source, common grid-return bus, capacitor terminal and current shunt.",
        "engineering/whole-amp/simulation/bias-reserve-proof.json",
    ),
    437: (
        "grid-bias-hold",
        "Proposed grid-bias hold-up path. Follow the detector wire before the diode, then the capacitor and both EL34 grid returns after it. The bar at the left of the diode is its cathode. The lower drawing adds a 100 kΩ resistor in the capacitor branch.",
        "engineering/whole-amp/simulation/grid-bias-hold.json",
    ),
    434: (
        "wire-pulldowns",
        "Break A disconnects one switch signal. Its 47.5 kΩ resistor discharges the input. Break B disconnects the combined signal. Its 330 kΩ resistor discharges the detector input. The model opens each wire separately.",
        "engineering/whole-amp/aux-supply/results/return-wire-response.json",
    ),
    433: (
        "timing-veto",
        "The backed detector senses the timing rail directly on SENSE1. SENSE2 watches the combined READY and timer outputs. Either open-drain output can pull the shared permit low.",
        "engineering/whole-amp/aux-supply/results/return-timing-veto.json",
    ),
    432: (
        "clock-power",
        "Both branches draw from the raw auxiliary rail. Stored energy powers the mute supervisor when the timing branch loses power. The dashed path still needs a verified circuit.",
        "engineering/whole-amp/aux-supply/results/return-clock-power.json",
    ),
    431: (
        "analog-gate-monitor",
        "Candidate connection for one floating switch. The divider samples the negative bias relative to the switch source. The controller powers the isolated monitor and reads the difference between its two outputs.",
        "engineering/whole-amp/aux-supply/results/return-analog-monitor.json",
    ),
    430: (
        "ready-echo",
        "The local supply monitor gates a returning clock. A pulse arriving before the central timer expires restarts its wait for the next pulse.",
        "engineering/whole-amp/aux-supply/results/return-false-echo.json",
    ),
    428: (
        "ready-echo",
        "One floating switch returns a clock signal while its supply is healthy. Missing transitions let the central timer expire and request mute. Functional drawing of the proposed CB-428 model.",
        "engineering/whole-amp/aux-supply/results/return-ready-link.json",
    ),
    429: (
        "ready-coupling",
        "The 20 kHz model adds the same capacitance at both switches. Each path already includes 6 pF. The central ground is ideal in this simulation.",
        "engineering/whole-amp/simulation/return-ready-capacitance.json",
    ),
}

FEEDBACK = {
    364: (
        "k3-release-paths",
        "When the player turns the reverb off, K3 must release to ground the spring signal. Current can still flow through two diode paths after Q2 switches off. Either path can delay the mute.",
    ),
    345: (
        "mable-return-filter",
        "With no pedal plugged in, the guitar signal still passes through J4 and U901 on its way to the tube mixer. Reusing an earlier gain setting after a filter change can make every note louder and leave less room before clipping.",
    ),
    344: (
        "signal-alias",
        "The effects transformer feeds the tube mixer. A trace that shows an unexpected tone can lead the builder to change the return circuit. Check how the instrument sampled the signal first.",
    ),
    169: (
        "main-layout",
        "The copper around pads and traces must carry the required current and still leave enough space for adjacent nets. The builder needs a board that the fabricator can reproduce.",
    ),
    170: (
        "main-layout",
        "A local copper check can miss a narrow connection elsewhere on the board. Review the rest of the routing before accepting current capacity or clearance.",
    ),
    213: (
        "main-layout",
        "Two traces may need to cross on the same side of the board. A soldered link would change where the builder must fit, insulate and inspect a wire.",
    ),
    176: (
        "tray",
        "When the power assembly sits inside the cabinet, a drill needs room behind its bit and around its chuck. Screw access can determine whether the builder can install or remove the assembly.",
    ),
}

EXISTING = {
    "k3-release-paths": (
        A + "design-review/evidence/relay.svg",
        "Frozen Reverb board. The pink route reaches D341 beside K3. The second release path runs through JR6 and the harness to D342 on PowerControl. The added resistors are absent here.",
    ),
    "mable-return-filter": (
        A + "simulation/mable-single-stage-filter.svg",
        "One-stage Mable filter model. U901 feeds the left edge of the drawing. Its gain adjustment sits upstream. The bridge and transformer follow the filter.",
    ),
    "signal-alias": (
        A + "simulation/signal-checks/results/alias.svg",
        "A 45 kHz component appears at 3 kHz when sampled at 48 ksample/s. This is a calculated example.",
    ),
    "cab": (
        A + "mechanical/evidence/received-cabinet-2026-11-21/speaker-offset-rear.jpg",
        "Received cabinet, rear view. The offset speaker opening constrains the space available inside this particular combo.",
    ),
    "tray": (
        A + "mechanical/review/three-board-chassis-concept.png",
        "Three-board chassis study. Read the board positions and service approach as a fit study.",
    ),
    "board": (
        REVIEW + "placement.svg",
        "Three-board placement study, viewed from the board side. Use the component and connector positions to locate the routing or clearance issue.",
    ),
    "main-layout": (
        A + "pcb-measured-r/review/Main-audit.svg",
        "Main-board layout snapshot from the measured-cabinet study. The linked checkpoint specifies the revision actually under test.",
    ),
    "reverb-layout": (
        REVIEW + "reverb-copper.svg",
        "Reverb-board copper plot from the three-board project. Component pads and connections locate the dry and spring circuitry.",
    ),
    "bank-fit": (
        A + "mechanical/review/reservoir-shelf.svg",
        "Reservoir shelf fit study. The capacitor bodies and mounting space are shown at the assembly scale.",
    ),
    "cooling": (
        A + "mechanical/review/aux-sink-fit.png",
        "Auxiliary heat-sink fit study. The drawing shows the location and service envelope of the cooling hardware.",
    ),
    "connector": (
        A + "harness-integration/results/mating-geometry.svg",
        "Drawing of the connector mating envelope. The housing extends beyond the soldered header footprint.",
    ),
    "wire": (
        A + "harness-integration/results/wire-dressing.svg",
        "Wire-dressing study. The connector exit and the first wire bend both take up service space.",
    ),
    "reverb-header": (
        A + "harness-integration/results/reverb-connector-candidate/board.svg",
        "Reverb connector trial on the board. The pads identify where the proposed control harness would attach.",
    ),
    "spring-tank": (
        A + "mechanical/evidence/received-tank-2026-11-20/05-tank-terminals.jpg",
        "Terminals on the received spring tank. The drive coil and pickup connect to different ends of the reverb circuit.",
    ),
    "meter": (
        A + "mechanical/evidence/received-tank-2026-11-20/06-dt9205a-meter.jpg",
        "Meter photographed with the received tank. A DC resistance measurement describes a winding at DC, while an audio-frequency impedance test needs an AC source.",
    ),
    "return-response": (
        A + "simulation/return-bridge-waveform.svg",
        "Calculated fixed-gain return response and clipped-wave replay from CB-383. This figure describes that named bridge model.",
    ),
    "restart-wave": (
        A + "simulation/return-playing-restart.svg",
        "Simulated output during a sustained note in CB-423. The dashed waveform is continuous play. The solid waveform shows what returns after mute release.",
    ),
    "feedback": (
        A + "effects-loop/results/loaded-feedback-diagnosis.png",
        "Loaded feedback comparison from the effects-loop diagnosis. The plots show why the return and its load must be considered together.",
    ),
    "effects-transformer-floor": (
        A + "mechanical/review/effects-transformer-floor.svg",
        "Two modeled front positions for the loose 1608A clear beside the mains transformer only with the 10-inch speaker; the narrow gaps need a physical fit check.",
    ),
    "return-jack": (
        "docs/design-journal/figures/j4-return-contact.png",
        "Actual J4 detail on the saved Main pedal-loop schematic. T is the returning pedal tip. TN is the internal normal contact.",
    ),
}


def figure_path(key):
    if key in SHEETS:
        return FIGURES / (key + ".png")
    if key in {"main-layout", "reverb-layout", "board", "reverb-header"}:
        return FIGURES / (key + ".svg")
    return ROOT / EXISTING[key][0]
