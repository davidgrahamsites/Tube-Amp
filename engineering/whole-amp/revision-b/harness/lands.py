"""Describe the original individual board contacts in order.

Codes denote removable interface studies. They do not authorize direct flying leads.
"""

MAIN=[
# set, signal, physical far end or disposition
('M-coil','+12V','JC001 at the coil supply branch'),
('M-grid','BIAS_OUT','JP002 protected bias feed to R33 and R34'),
('M-feed','B_EARLY','JP003 from C12'),
('M-feed','B_PRE','JP004 from C13 and C25. Feed V3 pin 6 separately from this node.'),
('RV2','CL_BASS_BOTTOM','RV2 Alpha lug 1'),
('RV1','CL_BASS_TOP','RV1 Alpha lug 1 and RV2 Alpha lugs 3 and 2'),
('V1','CL_G2','V1 pin 7 and RV3 Alpha lug 2'),
('V1','CL_IN','V1 pin 2'),
('V1','CL_K1','V1 pin 3'),
('V1','CL_K2','V1 pin 8'),
('V1','CL_P1','V1 pin 1'),
('V1','CL_P2','V1 pin 6'),
('RV1','CL_TREBLE_TOP','RV1 Alpha lug 3'),
('M-coil','COIL_CH','JC006 at the coil driver'),
('RV8','DIRTY_OUT','RV8 Alpha lug 2'),
('RV6','DR_BASS_BOTTOM','RV6 Alpha lug 1 and RV7 Alpha lug 1'),
('RV5','DR_BASS_TOP','RV5 Alpha lug 1 and RV6 Alpha lugs 3 and 2'),
('V3','DR_CF','V3 pin 8 before the split tone feed'),
('V2','DR_G2','V2 pin 7'),
('V3','DR_G3','V3 pin 2'),
('RV4','DR_GAIN_TOP','RV4 Alpha lug 3 after C8 and C131'),
('RV4','DR_GAIN_W','RV4 Alpha lug 2'),
('V2','DR_IN','V2 pin 2'),
('V2','DR_K1','V2 pin 3'),
('V2','DR_K2','V2 pin 8'),
('V3','DR_K3','V3 pin 3'),
('V2','DR_P1','V2 pin 1'),
('V2','DR_P2','V2 pin 6'),
('V3','DR_P3','V3 pins 1 and 7 with one insulated jumper at the socket'),
('RV5','DR_TREBLE_TOP','RV5 Alpha lug 3'),
('internal','CLEAN_OUT','No wire. Join C6, R43, R901 and JM044 internally.'),
('M-ref','GND','Quiet reference at GB1. Check all parallel signal returns.'),
('M-grid','GRID_A_FEED','R36 input. R36 output goes to V5 pin 5.'),
('M-grid','GRID_B_FEED','R37 input. R37 output goes to V6 pin 5.'),
('M-in','INPUT','J1 tip. J1 tip break and sleeve go to the quiet return.'),
None, # JM036 is the existing three-position plug from JR5
('M-fb','OT_4','Kelvin pickoff at the green OT lead before S3 lug 3. Sense only.'),
('V4','PI_G1','V4 pin 2'),
('V4','PI_G2','V4 pin 7'),
('V4','PI_K','V4 pins 3 and 8 with one insulated jumper at the socket'),
('V4','PI_P1','V4 pin 1'),
('V4','PI_P2','V4 pin 6'),
('RV9','PRES_TOP','RV9 Alpha lug 3 after R150'),
('internal','CLEAN_OUT','No wire. Same node as JM031. Keep away from the effects cable.')]

CONTROL={
 1:('C-coil','+12V','Separate branches to JM001 and JR6 pin 4. Include relay transients.'),
 2:('C-rails','+15V','Separate branches to JM903 pin 1 and JR6 pin 1'),
 3:('C-rails','-15V','Separate branches to JM903 pin 3 and JR6 pin 3'),
 6:('C-coil','COIL_CH','JM014 at K1 and K2'),
 7:('C-coil','COIL_REV','JR6 pin 5 at K3'),
 10:('C-rails','GND','JM903 pin 2 and JR6 pin 2. Return SW3 and the local logic separately.'),
 11:('C-reset','MR_N','SW3 reset contact. Return through the logic ground. No outside control voltage.')}

POWER=[
 ('P-bias','BIAS_AC','T1 violet tap. Return through the high-voltage center tap.'),
 ('P-bias','BIAS_OUT','JM002. Check bias at both grid feeds. A good source alone cannot prove this path.'),
 ('P-feed','B_EARLY','JM003. Include the second discharge monitor pickup at the source.'),
 ('P-feed','B_PRE','JM004. Include V3 pin 6 downstream.'),
 ('P-raw','B_RAW','Staged charge output, OT red center tap and choke input. Use distinct branch terminals.'),
 ('P-raw','B_RECT','Rectifier output to protected staged charge input. No direct B_RAW link.'),
 ('P-raw','B_SCREEN','Choke output at C26. Feed JP020 and JP022 from the unregulated node.'),
 ('P-ct','GND','T1 red/yellow high-voltage center tap to C29 and C30 negative return. Keep the pulsed loop local.'),
 ('P-heat','PRE_HEAT_A','Converter output positive and V1–V4 pin 4. Reference branch only.'),
 ('P-heat','PRE_HEAT_B','Converter output negative and V1–V4 pin 5. Reference branch only.'),
 ('P-hv','HV_A','T1 red end A at D3. Identify the half that carries the violet tap.'),
 ('P-hv','HV_B','T1 other red end B at D5. Keep the two reds distinct.')]


def lands():
    assert len(MAIN)==44 and len(POWER)==12
    m={f'JM{i:03}':z for i,z in enumerate(MAIN,1) if z}
    c={f'JC{i:03}':z for i,z in CONTROL.items()}
    p={f'JP{i:03}':z for i,z in enumerate(POWER,1)}
    return {**m,**c,**p}
