"""Select source-linked data plots for journal checkpoint entries.

Inputs are the checkpoint ID, source table scope, journal page and figure renderer.
The output is HTML figure markup linked to the canonical result source.
"""

import re
from journal_plot import scalar_column, table_candidates, render
from figure_sources import ROOT


def add_plot(scope, page, number, figure, table_anchor):
    if number in {455, 456, 457}:
        return ""
    if number == 443:
        source = ROOT / "engineering/whole-amp/simulation/return-gain-distribution.json"
        image = ROOT / "engineering/whole-amp/simulation/return-gain-distribution.svg"
        return figure(page, image,
                      "Final-cycle extrema from the split through V4 grid 1 and the driver side of the output resistor. The model compares the original full-level source and separate lower-level trials; it is not hardware or acoustic evidence.",
                      source, label="CB-443 canonical result")
    if number == 442:
        source = ROOT / "engineering/whole-amp/simulation/return-filter-redesign.json"
        image = ROOT / "engineering/whole-amp/simulation/return-filter-redesign.svg"
        return figure(page, image,
                      "The plot shows small-signal gain relative to the native reference. The lower panel enlarges 16–20 kHz. The four fitted cases are shown at the high-output 60 K component-drift endpoints; this is not a large-signal waveform or a hardware measurement.",
                      source, label="CB-442 redesign receipt")
    if number == 441:
        source = ROOT / "engineering/whole-amp/simulation/return-filter-parts.json"
        image = ROOT / "engineering/whole-amp/simulation/return-filter-parts.svg"
        return figure(page, image,
                      "The green band is the JR1 acceptance range. Blue spans show the calculated candidate corners; red points show direct 5 ns switched runs with no added switch-node capacitance. The plot compares modeled signal levels, not measured hardware.",
                      source, label="Tolerance and direct-run data")
    if number == 440:
        source = ROOT / "engineering/whole-amp/simulation/residual-monitor-decay.json"
        return figure(page, source.with_suffix(".svg"),
                      "Discharge with an open upper balancing resistor. The total falls below 4 V while the upper capacitor still has nearly 14 V across it. The lower panel enlarges the two voltage crossings.",
                      source, label="Passive discharge calculations")
    if number == 439:
        source = ROOT / "engineering/whole-amp/simulation/independent-bias-transfer.json"
        return figure(page, source.with_suffix(".svg"),
                      "Top: the original main bias takes over at 198 V mains. Bottom: two warm shutdown simulations show the voltage left at the output-tube plates and screens after the primary opens.",
                      source, label="Startup voltage samples")
    if number == 438:
        source = ROOT / "engineering/whole-amp/simulation/bias-reserve-proof.json"
        return figure(page, source.with_suffix(".svg"),
                      "At 242 V the open element shows normal voltage before the test. During the test its terminal falls rapidly. The connected 10 µF capacitor supplies current throughout the measured interval.",
                      source, label="Capacitor and shunt traces")
    if number == 437:
        source = ROOT / "engineering/whole-amp/simulation/grid-bias-hold.json"
        return figure(page, source.with_suffix(".svg"),
                      "Grid supply, main rail and hotter EL34 plate power during a bias-reservoir short. Each curve uses the indicated simulated circuit.",
                      source, label="Hold-up circuit simulations") + figure(
                          page, source.with_name("grid-bias-component-faults.svg"),
                          "At 242 V a shorted hold capacitor reaches 46.51 W in the direct circuit. The 100 kΩ branch reduces this to 16.25 W. Its short remains undetected through the 3.6 s fault window.",
                          source.with_name("grid-bias-hold-branch.json"), label="Resistor-branch fault cases")
    if number == 436:
        source = ROOT / "engineering/whole-amp/simulation/output-bias-loss.json"
        return figure(page, source.with_suffix(".svg"),
                      "The upper plot times the protection command from the loss of bias. The lower plot follows the hotter EL34 after the primary contact opens. Dashed command curves use a proposed ideal voltage detector.",
                      source, label="Simulated fault and shutdown cases")
    if number == 435:
        source = ROOT / "engineering/component-selection/evidence/bias-resistor-screen/runs/r40-pulse.json"
        return figure(page, source.with_suffix(".svg"),
                      "R40 power during the first 60 ms of a normal start, a shorted reservoir capacitor and a rectifier short after charging. Each panel shows the simulated case with the largest peak for that event.",
                      source, label="Bias-supply simulations")
    if number == 434:
        source = ROOT / "engineering/whole-amp/aux-supply/results/return-wire-response.json"
        return figure(page, source.with_suffix(".svg"),
                      "Delay from a wire break until the backed supervisor removes permission. The individual-input bars combine calculated input decay with a nominal detector simulation. The combined-signal bars use the nominal detector simulation.",
                      source, label="Fault-response cases")
    if number == 433:
        source = ROOT / "engineering/whole-amp/aux-supply/results/return-timing-veto.json"
        return figure(page, source.with_suffix(".svg"),
                      "Time from a driven-low output or a cut status wire to a valid low on shared permission. Both traces use the nominal TI detector model.",
                      source, label="Fault-response record")
    if number == 432:
        source = ROOT / "engineering/whole-amp/aux-supply/results/return-clock-power.json"
        return figure(page, source.with_suffix(".svg"),
                      "U4 must receive at least 13 V. Each point is the lowest U4 input among 72 supply cases for that power source and load.",
                      source.with_name("return-raw-clock.json"), label="Raw-feed supply results")
    if number == 431:
        source = (
            ROOT / "engineering/whole-amp/aux-supply/results/return-analog-monitor.json"
        )
        return figure(
            page,
            source.with_suffix(".svg"),
            "The controller needs 8.0 V at the U5 input. Each point is the lowest simulated input among the three selected supply cases.",
            source,
            label="Supply replay",
        )
    if number == 430:
        source = (
            ROOT / "engineering/whole-amp/aux-supply/results/return-false-echo.json"
        )
        return figure(
            page,
            source.with_suffix(".svg"),
            "Two pulse spacings were tested. The dashed line shows the 100 µs command deadline. Values are calculated at the timer output.",
            source,
            label="Timing cases",
        )
    for table, source, frag in table_candidates(scope, page):
        if source == page:
            frag = table.get("id") or table_anchor(table)
        elif number is not None:
            named = re.search(r"cb[-_]?(\d+)", frag, re.I)
            if named and int(named[1]) != number:
                continue
        series = scalar_column(table, source, frag)
        if series:
            caption = f"{series.quantity} ({series.unit}). The labels identify the {series.category} cases in the source table."
            return figure(
                page, render(series), caption, source, series.anchor, "Source table"
            )
    return ""

