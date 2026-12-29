"""Map the two V3 sections and the Drive controls to the terminals on Main."""
import re
import numpy as np

# Positive current leaves copper at the named contact. Source is the opposite sum.
# J1003.1 carries both plate 1 and grid 2 off board. Pin 5 has no board net.
SINKS={
 'DR_K2':{'C10.1':'C10','R16.1':'R16'},
 'DR_K3':{'C14.1':'C14','R20.1':'R20'},
 'DR_P3':{'R21.2':'-0.5*R21','R146.2':'-0.5*R21'},
 'DR_CF':{'R22.1':'0.5*R22','R145.1':'0.5*R22','C140.1':'Cdba RCdba','R140.1':'RTa'},
 'DR_FEED':{'R23.1':'R23','R144.1':'RDTref','C15.1':'C15'},
 'DR_HALF':{'C141.1':'Cdbb RCdbb','R141.2':'-RTb','R142.1':'RTc'},
 'DR_TONE':{'C16.1':'C16','C17.1':'C17'},
 'DR_BASS_BOTTOM':{'J1016.3':'-RV6B','J1017.1':'RV7A'},
 'DR_BASS_TOP':{'J1015.3':'-RV5B','J1016.1':'RV6A','J1016.2':'RV6B -RV6A'},
 'DR_TREBLE_TOP':{'J1015.1':'RV5A'},
 'B_PRE':{'R21.1':'0.5*R21','J1003.4':'R20 C14 R22 RTa Cdba RCdba -R21 -R18 R19',
          'R29.1':'R29','R30.1':'R30','R146.1':'0.5*R21'},
}
ANCHOR={'DR_K2':'J1002.6','DR_K3':'J1003.3','DR_P3':'J1003.1','DR_CF':'J1003.6',
        'DR_FEED':'C141.2','DR_HALF':'C140.2','DR_TONE':'R23.2','DR_BASS_BOTTOM':'C17.2',
        'DR_BASS_TOP':'C16.2','DR_TREBLE_TOP':'C15.2','B_PRE':'J1007.2'}
# Independent source branches where available. CTmid is a modeled shunt with no footprint.
CHECK={'DR_FEED':'Cdbb RCdbb','DR_HALF':'Cdba RCdba -CTmid',
       'DR_TONE':'R23','DR_BASS_BOTTOM':'C17','DR_BASS_TOP':'C16','DR_TREBLE_TOP':'C15'}
# Branch orientations belong to the warm circuit. Keep the two 200 kOhm pairs explicit.
NODES={
 'C10':'dr_k2 0','R16':'dr_k2 0','C14':'dr_k3 0','R20':'dr_k3 0',
 'R18':'dr_c3 dr_g3','R19':'dr_g3 0','R21':'b_pre dr_p3','R22':'dr_cf 0',
 'R29':'b_pre pi_p1','R30':'b_pre pi_p2','RTa':'dr_cf gt1','RTb':'gt1 midt',
 'RTc':'midt gt2','Cdba':'dr_cf midt','RCdba':'dr_cf midt','Cdbb':'midt dr_feed',
 'RCdbb':'midt dr_feed','CTmid':'midt 0','RDTref':'dr_feed 0','R23':'dr_feed dr_tone',
 'C15':'dr_feed dr_treble_top','C16':'dr_tone dr_bass_top','C17':'dr_tone dr_bass_bottom',
 'RV5A':'dr_treble_top dr_treble_w','RV5B':'dr_treble_w dr_bass_top',
 'RV6A':'dr_bass_top dr_bass_top','RV6B':'dr_bass_top dr_bass_bottom',
 'RV7A':'dr_bass_bottom 0'}

def forms(cards,deck,pcb,model):
    assert set(SINKS)==set(ANCHOR)
    for k,n in NODES.items():
        assert cards[k]['nodes']==n.split()
    assert all(float(cards[k]['value'])==1.e5 for k in ('R21','R22'))
    for ref,value in [('R21','200k'),('R146','200k'),('R22','200k'),('R145','200k'),
                      ('R144','10M'),('C140','470n'),('C141','470n'),('J1003','V3')]:
        root='(property "Reference" "'+ref+'"'
        assert pcb.count(root)==1 and re.search(r'\(property "Value" "([^"]+)"',
            pcb[pcb.index(root):][:1100])[1]==value
    for line in ['XV3_1 DR_P3 DR_G3 DR_K3 12AX7A','XV3_6 B_PRE DR_P3 DR_CF 12AX7A']:
        assert line in deck.splitlines()
    assert str(model) in deck
    body=[x.split()[:3] for x in model.read_text(errors='replace').splitlines()
          if re.match(r'^[A-Za-z]',x)]
    assert [x[1:]for x in body if set(x[1:])&{'A','K','G'}]==[
        ['A','K'],['G','K'],['G','K'],['G','A'],['A','K']]


def vector(keys,formula):
    a=np.zeros(len(keys))
    for term in formula.split():
        x=term.lstrip('-').split('*')
        value=float(x[0]) if len(x)==2 else 1.
        assert x[-1] in NODES
        a[keys.index(x[-1])]+= -value if term.startswith('-') else value
    return a


def evaluate(net,group,tiles,keys,gram,average):
    sinks=SINKS[net]
    assert list(sinks)==group['sinks'] and ANCHOR[net]==group['anchor']
    assert group['residual']<1.e-6 and group['reciprocity_ohm']<1.e-7
    assert tiles.shape==(group['rows'],4+len(group['elements']))
    R=np.array(group['terminal_ohm'])
    assert np.linalg.eigvalsh(R).min()>-1.e-12
    M=np.stack([vector(keys,s) for s in sinks.values()])
    A=M.sum(axis=0)
    K=M@gram@M.T
    assert np.allclose(K,K.T,rtol=1.e-10,atol=1.e-20)
    assert np.linalg.eigvalsh(K).min()>-1.e-18
    rms=lambda v:float(np.sqrt(max(float(v@gram@v),0.)))
    flux=tiles[:,4:]@np.array([K[i,j]for i,j in group['elements']])
    total=float((K*R).sum())
    assert total>=0. and abs(flux.sum()-total)<=max(1.e-24,3.e-5*total)
    assert flux.min()>=-max(1.e-24,1.e-7*total)
    d=np.sqrt(np.maximum(0.,np.diag(R@K@R.T)))
    pins={p:dict(mean_A=float(v@average),rms_A=rms(v),drop_rms_V=float(d[i]),terms=sinks[p])
          for i,(p,v) in enumerate(zip(sinks,M,strict=True))}
    row=dict(anchor=ANCHOR[net],into_board_mean_A=float(A@average),into_board_rms_A=rms(A),
             sinks=pins,foil_W=total,tiles=len(tiles),foil_tile_error_W=float(abs(flux.sum()-total)),
             diagonal_only_W=float(R.diagonal()@K.diagonal()),max_rms_drop_V=float(d.max()),
             grid_mm=group['grid_mm'])
    if net in CHECK:
        check=vector(keys,CHECK[net])
        row.update(source_formula=CHECK[net],source_rms_A=rms(check),difference_rms_A=rms(A-check),
                   difference_signed_A=float((A-check)@average))
    if net=='B_PRE':
        direct=vector(keys,'R20 C14 R22 RTa Cdba RCdba -R18 R19 R29 R30')
        assert np.array_equal(A,direct)
        row.update(plate_vs_cathode_A=rms(M[1]-vector(keys,'R22 RTa Cdba RCdba')),
                   grid_A=rms(vector(keys,'R18 -R19')))
    return row
