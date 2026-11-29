# Main audio schematic sheets

Owner: electric prototype integration. Open the Main root schematic in ../boards/.

Inputs: the preserved Main assembly schematic under ../../pcb/Main, the current physical footprints, the routed Reverb interfaces and the CB-070/079 recovery circuit.

Process: Edit native schematics on the Main project hierarchy. main_pedal_loop owns the low-voltage jack and gain circuit. main_pa_return owns the high-voltage gain and filter. main_return_contacts owns the optical contacts. main_loop_harness owns the connectors, PA reservoir and its local reference bond. The numbered sheets retain the existing Main circuit.

Outputs: editable sheets and the local PA and PhotoMOS symbol library. Derived measurements belong in ../review/.

Human check: Trace the signal from K2 through each normalled jack state, then to the independent Reverb input and back to C19. Check the physical package against the manufacturer drawing before placing new parts.

CB-133. main_pedal_loop owns both channel dividers, the U900 dual follower and the four throw resistors. main_06 owns the K2 contacts. main_12 owns the CLEAN_OUT terminals JM031 and JM044. Renegade_Loop.kicad_sym holds the OPA2134 DIP-8 symbol.

CB-170. C928 and C929 use the through-hole CD15 and CD19 trial packages. Check the slot on C928 and use the two actual body outlines in floorplan work.
