# Main audio schematic sheets

Owner: electric prototype integration. Open the Main root schematic in ../boards/.

Inputs: the preserved Main assembly schematic under ../../pcb/Main, the current physical footprints, the routed Reverb interfaces and the CB-070/079 recovery circuit.

Process: Edit native schematics on the Main project hierarchy. main_pedal_loop owns the low-voltage jack and gain circuit. main_pa_return owns the high-voltage gain and filter. main_return_contacts owns the optical contacts. main_loop_harness owns the connectors, PA reservoir and its local reference bond. The numbered sheets retain the existing Main circuit.

Outputs: editable sheets and the local PA and PhotoMOS symbol library. Derived measurements belong in ../review/.

Human check: Trace the signal from K2 through each normalled jack state, then to the independent Reverb input and back to C19. Check the physical package against the manufacturer drawing before placing new parts.
