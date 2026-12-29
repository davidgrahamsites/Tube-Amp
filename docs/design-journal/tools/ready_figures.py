"""Draw the functional models tested in the READY studies."""

from figure_sources import FIGURES


def write(name, title, body, height=218):
    src = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {height}" role="img" style="background-color:#000" aria-label="{title}">
<title>{title}</title><rect width="760" height="{height}" fill="#000"/>
<style>text{{font:16px sans-serif;fill:#f4f6fa}} .part{{fill:#fff18b;font-weight:bold}} .wire{{fill:none;stroke:#4eeaa5;stroke-width:2}} .device{{fill:#241a29;stroke:#ff78bd;stroke-width:2}}</style>
{body}
</svg>'''
    (FIGURES / (name + ".svg")).write_text(src)


def main():
    write(
        "wire-pulldowns",
        "Where a broken wire removes effects-return permission",
        """
<text x="18" y="29" class="part">Individual switch signal</text>
<text x="410" y="29" class="part">Combined switch signal</text>
<text x="18" y="74">READY</text><text x="18" y="96">or timer</text>
<path class="wire" d="M73 80h24m20 0h113M147 80v34m0 32v14m-10 0h20m-15 5h10"/>
<rect x="138" y="114" width="18" height="32" class="device"/>
<circle cx="147" cy="80" r="4" fill="#4eeaa5"/>
<text x="163" y="138">47.5 kΩ</text>
<rect class="device" x="230" y="55" width="110" height="50" rx="3"/>
<text x="240" y="77">74HCS21</text><text x="240" y="97">4-input AND</text>
<text x="343" y="58">ALL_GOOD</text>
<path class="wire" d="M340 80h64m20 0h37m65 0h83M550 80v34m0 32v14m-10 0h20m-15 5h10"/>
<rect x="461" y="71" width="65" height="18" class="device"/><text x="461" y="113">487 kΩ</text>
<circle cx="550" cy="80" r="4" fill="#4eeaa5"/><rect x="541" y="114" width="18" height="32" class="device"/>
<text x="567" y="138">330 kΩ</text>
<rect class="device" x="609" y="55" width="135" height="50" rx="3"/>
<text x="619" y="77">TPS3780A</text><text x="619" y="97">SENSE2</text>
<g stroke="#ffc15e" stroke-width="2" fill="#000"><circle cx="97" cy="80" r="3"/><circle cx="117" cy="80" r="3"/>
<circle cx="404" cy="80" r="3"/><circle cx="424" cy="80" r="3"/><path d="M99 77l15-11m292 11 15-11"/></g>
<text x="90" y="59" class="part">A</text><text x="414" y="102" class="part">B</text>
<text x="18" y="194">A · Open one of four inputs</text><text x="402" y="194">B · Open the wire before the divider</text>
<text x="18" y="222">Only one break is applied at a time. Both resistor returns use control ground.</text>""",
        height=240,
    )
    write(
        "timing-veto",
        "Independent timing rail and status detectors on backed power",
        """
<text x="15" y="23" class="part">Timing supply · 3.3 V</text><text x="490" y="23" class="part">Backed supply · 5 V</text>
<text x="15" y="61">Timing rail</text><path class="wire" d="M110 56h111m56 0h186"/>
<rect class="device" x="221" y="47" width="56" height="18"/><text x="218" y="89">487 kΩ</text>
<circle cx="333" cy="56" r="4" fill="#4eeaa5"/><path class="wire" d="M333 56v23m0 27v7m-10 0h20m-16 4h12"/>
<rect class="device" x="325" y="79" width="16" height="27"/><text x="349" y="100">301 kΩ</text>
<text x="15" y="131">READY 1 · TIMER 1</text><text x="15" y="154">READY 2 · TIMER 2</text>
<rect class="device" x="15" y="169" width="140" height="42" rx="3"/><text x="32" y="195">74HCS21 AND</text>
<path class="wire" d="M155 188h66m56 0h186"/><rect class="device" x="221" y="179" width="56" height="18"/>
<text x="219" y="220">487 kΩ</text><circle cx="333" cy="188" r="4" fill="#4eeaa5"/>
<path class="wire" d="M333 188v24m0 27v8m-10 0h20m-16 4h12"/>
<rect class="device" x="325" y="212" width="16" height="27"/><text x="348" y="232">750 kΩ</text>
<rect class="device" x="463" y="38" width="146" height="171" rx="3"/>
<text x="475" y="63">SENSE1</text><text x="475" y="133" class="part">TPS3780A</text><text x="475" y="194">SENSE2</text>
<path class="wire" d="M609 72h27v106h-27m27-54h93m-10 -5 10 5 -10 5"/>
<circle cx="636" cy="124" r="4" fill="#4eeaa5"/><text x="646" y="108">Permit</text>
<text x="15" y="283">330 kΩ to ground at each AND input</text><text x="411" y="283">39 kΩ pulls permit to backed 5 V</text>""",
        height=302,
    )
    write(
        "clock-power",
        "Power paths for the effects-return mute controller",
        """
<text x="16" y="28" class="part">Timing power · proposed raw feed</text>
<text x="16" y="70">Raw supply</text><path class="wire" d="M105 65h14m54 0h32m108 0h43"/>
<rect class="device" x="119" y="56" width="54" height="18"/><text x="114" y="98">5.1 kΩ</text>
<rect class="device" x="205" y="43" width="108" height="45" rx="3"/><text x="220" y="71">3.3 V LDO</text>
<rect class="device" x="356" y="42" width="375" height="47" rx="3"/><text x="369" y="71">Clock, two echo receivers and two timers</text>
<text x="16" y="143" class="part">Backup control power</text><text x="16" y="182">Raw supply</text>
<path class="wire" d="M105 176h23m164 0h24m218 0h49m-9 -5 9 5 -9 5"/>
<rect class="device" x="128" y="154" width="164" height="43" rx="3"/><text x="140" y="182">Stored 5 V supply</text>
<rect class="device" x="316" y="154" width="218" height="43" rx="3"/><text x="327" y="182">Supervisor and mute latch</text>
<text x="590" y="182">Mute command</text>
<path d="M429 89v65" stroke="#91baff" stroke-width="2" stroke-dasharray="6 4"/>
<text x="441" y="126">3.3 V loss veto still to verify</text>""",
    )
    write(
        "analog-gate-monitor",
        "Analog gate-supply monitor with independent power",
        """
<text x="20" y="26" class="part">One floating switch</text><text x="462" y="26" class="part">Controller side</text>
<text x="20" y="59">Negative bias</text><path class="wire" d="M129 54H145m68 0h43v71m0-43h80"/>
<rect class="device" x="145" y="44" width="68" height="20"/><text x="147" y="90">200 kΩ</text>
<rect class="device" x="246" y="125" width="20" height="38"/><text x="173" y="149">10 kΩ</text>
<path class="wire" d="M256 163v29h-90m90 0h60v-47h20"/><circle cx="256" cy="82" r="4" fill="#4eeaa5"/>
<text x="20" y="198">Switch source</text><rect class="device" x="336" y="48" width="188" height="118" rx="4"/>
<text x="346" y="85">INP</text><text x="346" y="151">INN, HGND</text><text x="402" y="116" class="part">AMC3330</text>
<path d="M450 48v47m0 30v41" stroke="#91baff" stroke-dasharray="4 4"/><path class="wire" d="M562 53h-38m10 -5 -10 5 10 5"/>
<text x="570" y="59">5 V power</text><path class="wire" d="M524 114h38m-9 -5 9 5 -9 5"/>
<text x="570" y="106">OUTN − OUTP</text><text x="570" y="139">Permit only inside</text><text x="570" y="162">the voltage window</text>
<text x="337" y="201">One isolated monitor per gate supply</text>""",
    )
    write(
        "ready-echo",
        "Loss of the returned clock requests mute",
        """
<text x="22" y="32" class="part">Floating switch supply</text><text x="413" y="32" class="part">Central control</text>
<path d="M349 44V204" stroke="#91baff" stroke-dasharray="5 5"/><text x="262" y="59" fill="#91baff">Isolation</text>
<rect class="device" x="22" y="78" width="212" height="98" rx="4"/><text x="35" y="106">Supply monitor</text><text x="35" y="133">allows clock echo</text><text x="35" y="158">while READY is high</text>
<path class="wire" d="M470 87H234m9 -5 -9 5 9 5"/><text x="443" y="72">Clock from central control</text>
<path class="wire" d="M234 146H414m-9 -5 9 5 -9 5"/>
<rect class="device" x="414" y="122" width="313" height="62" rx="4"/><text x="426" y="148">Echo retriggers the timer.</text><text x="426" y="172">Missing edges request latched mute.</text>""",
    )
    write(
        "ready-coupling",
        "Two equal capacitive paths in the 20 kHz model",
        """
<text x="32" y="33" class="part">Floating switch A</text><text x="438" y="33" class="part">Floating switch B</text>
<g class="wire"><path d="M111 52V90m0 12v49h409v-49m0-12V52M82 90h58m-58 12h58m351-12h58m-58 12h58M315 151v20m-19 0h38m-32 7h26m-20 7h14"/></g>
<circle cx="111" cy="52" r="4" fill="#fff18b"/><circle cx="520" cy="52" r="4" fill="#fff18b"/>
<text x="152" y="100">6 pF + added</text><text x="560" y="100">6 pF + added</text>
<text x="263" y="211">Ideal central ground</text>""",
    )


if __name__ == "__main__":
    main()
