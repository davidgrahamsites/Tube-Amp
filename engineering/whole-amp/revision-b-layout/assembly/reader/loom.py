"""Compare the rejected wiring with the routed control board and the proposed harness."""
from base import *
from catalog import read,natural,attachments
from seating import display

def keys():
    q=read('keying')['trials']['goal']
    witness=read('witness');sites=q['design'];fixture=read('fixture')['trials']
    screens=read('plug_space')['fixtures']
    assert q['test']['counts']=={'matched':9,'rejected':123,'single_missing':682,'single_extra':682,'minimum_stops':2}
    assert len(witness['stop_checks'])==123
    options=''.join(f'<option>{k}</option>' for k in sorted(sites))
    opts=''.join(f'<option value="{i}">{k}</option>'for i,k in enumerate(['As drawn','Flip left to right','Flip top to bottom','Turn 180°']))
    lines=[]
    for k,v in sorted(sites.items()):
        a=fixture['goal']['positions'][k];box=screens['goal'][k]
        lines.append([link('#'+k,k),esc(v['mate']),a['side'].capitalize(),f"{a['shift']:+g}",str(a['base']),f"{box['nearest'][0]:.3f}",f"{box['registered'][0]:.3f}",link('fixtures/'+k+'.step','STEP ↓')])
    return f'''<section id="keys"><div class="eyebrow">02 &nbsp; / &nbsp; Mistake prevention</div><h2>Try the wrong plug</h2>
    <p>Pick a plug. Pick a header with the same housing. Turn the key. The diagram shows a separate alignment fixture. Red marks show teeth that hit solid material. The fixture would need to stop a wrong plug before its electrical contacts touch.</p>
    <div class="card key-demo"><div class="control">
      <label>Plug key<select id="sender">{options}</select></label>
      <label>Header guide<select id="receiver"></select></label>
      <label>Orientation<select id="turn">{opts}</select></label>
      <div class="actions"><button id="match">Match</button><button id="mistake">Wrong plug</button></div></div>
    <div class="keybox"><div id="physical"></div><div id="verdict" aria-live="polite"></div></div></div>
    <p>On the full proposal, nine guides cover 12 pairs that could otherwise be swapped. All nine correct pairs passed the model. All 123 wrong combinations stopped. All 682 single missing-tooth cases and all 682 extra-hole cases still stopped.</p>
    <details class="card"><summary>Guide positions and checks</summary>
    {table(['Guide','Plug','Side','Shift, mm','Lift, mm','Centered, mm','Offset, mm','Pair'],lines)}
    <p>The first layout missed two places. Slide the J1104 sample 10.5 mm along its edge. Lift the J1112 sample 4 mm. The two gaps use centered and offset plug boxes. Keep the guide independent of the purchased plug. Use the figures only to compare fixture options.</p>
    {math(r'g_{R220}=4.00-0.45-0.10-0.15-0.20=3.10~\mathrm{mm}')}
    <p>R220 uses a 0.45 mm body and a 0.10 mm tolerance. The calculation assumes 0.15 mm for solder and 0.20 mm for the fixture. Check the <a href="{esc(witness['r220']['source']['url'])}">R220 drawing</a>. The axial stop study uses a 1 mm trial entry. The smallest material overlap was {witness['min_intersection_mm3']:.2f} mm³.</p>
    <p>With only the P1 panel change, 32 of 41 guides found space. Nine remain open. {', '.join(fixture['panel']['open'])}. Allow for the latch, cable exit, mechanical support, insertion order, insulation, wear and handling errors.</p>
    <p><a href="evidence/keying.json">Key patterns</a> · <a href="evidence/witness.json">Solid checks</a> · <a href="evidence/fixture.json">Guide positions</a></p></details></section>'''
def control():
    board=read('direct_identity')
    rows=[]
    for r in sorted(board['control_map'],key=lambda x:(natural(x['control']),int(x['terminal']))):
        ref=r['control']
        rows.append([link('view/index.html#panel/'+ref,ref+'.'+r['terminal']),esc(r['function']),r['track'],esc(r['net']),esc(r['old'] or 'Local'),esc(', '.join(r['join'])or 'Local')])
    assert len(rows)==30
    return f'''<section id="panel"><div class="eyebrow">01 &nbsp; / &nbsp; Routed change</div><h2>Trace the controls</h2>
    <div class="split"><div><p>RV1 through RV9 take the direct path. The two treble wipers stay on the panel. The blade carries 11 signal contacts and two grounds. The custom socket study leaves seven of 20 positions vacant.</p>
    <p>Keep lug 1 of RV7 on DR_BASS_BOTTOM. Ground lugs 2 and 3. Keep RV9 lug 3 on PRES_TOP. The control direction matters.</p>
    <p>Use J902 for the three RV602 connections. Keep its wiper on the reader input. JR7 carries the processed reverb command. Do not plug J902 into JR7.</p>
    <div class="actions"><a href="view/index.html#pair" class="dark">Turn the joined boards ↗</a><a href="view/index.html#panel/RV7">Inspect RV7</a></div></div>
    <a class="boardcard" href="view/index.html#panel"><img src="evidence/panel.png" alt="Ten controls and the selective socket on Panel P1"></a></div>
    <details class="card"><summary>All 30 control terminals</summary>{table(['Terminal','Control','Travel','Net','Earlier header','Panel link'],rows)}
    <p><a href="evidence/direct_identity.json">Main contact record</a> · <a href="evidence/panel_identity.json">Panel contact record</a></p></details></section>'''
def branches(h,a):
    records=[]
    for g in a['groups']:
        key=g['id']
        if key[0]not in 'HB':continue
        groups=[s for s in h['sections'] if s['kit']==key]
        n=sum(len(s['entries']) for s in groups)
        assert n==g['paths']
        block=''
        for s in groups:
            table_rows=[]
            for ent in s['entries']:
                table_rows.append([ent['id'],esc(ent['path']),ent['cores'],esc(ent['start']),esc(ent['end']),esc(', '.join(ent['pins'])or 'Open')])
            block+=f'<h3>{esc(s["caption"])}</h3><p>{esc(s["practice"])}</p>'+table(['ID','Path','Cores','End A','End B','Known board pins'],table_rows)
        records.append(f'<details class="card" id="{key}"><summary>{key} &nbsp; {esc(g["title"])} <small> · {n} paths · {g["cores"]} cores</small></summary>{block}</details>')
    return ''.join(records)
def batches(h):
    return table(['Amps','Paths','Conductors','End labels'],[[k]+[f"{v[c]:,}"for c in ('paths','conductors','marks')]for k,v in h['batches'].items()])
def contacts(h):
    lookup=attachments()
    info=display()
    rows=''
    for k in sorted(lookup,key=natural):
        q=info[k]; plugs=lookup[k]
        pins=[v for v in h['sites']['ports']if v['port'].split('.')[0]==k]
        assert pins,k
        records=[[v['port'],esc(v['net']or 'Unused'),v['state'].capitalize(),esc(', '.join(v['path'])or '—'),esc(v['far_end']or 'Open')]for v in pins]
        linked=' · '.join(link('view/hardware.html#'+t,name)for t,name in zip(plugs,['Plug model','Crimp model']))
        steps=[a for a,b in h['sites']['stages'].items()if k in b]
        which='Kept in proposal' if 'goal'in steps else 'Moves in proposal'if 'panel'in steps else 'Removed on Main P1'
        rows+=f'''<article id="{k}" data-header="{k}" hidden><h3>{k} &nbsp; · &nbsp; {esc(pins[0]['mate'])}</h3><p>{which}. {esc(q['limit'])}</p>
        <p>{link("view/index.html#"+q['board']+"/"+k,"See header")} · {link("fit.html#"+("travel"if k=="J1109"else "seating"),"Fit check")} · {linked} · {link('packages.html#'+q['board']+'-'+k,'Drawings')}</p>
        {table(['Location','Net','Proposal','Paths','Earlier destination'],records)}</article>'''
    opts=''.join(f'<option>{k}</option>' for k in sorted(lookup,key=natural))
    return f'''<section id="ports"><div class="eyebrow">03 &nbsp; / &nbsp; Connector index</div><h2>Check a header</h2>
    <p>The proposal retains 32 original pin positions. It moves 130 and leaves 20 vacant. It adds three at J902. Four original pins feed several branches. Check every branch before changing the board.</p>
    <div class="card"><div class="control"><label>Header<select id="location">{opts}</select></label><div class="tabs"><button data-site="J1101">J1101</button><button data-site="J1102">J1102</button><button data-site="J1112">J1112</button><button data-site="J902">J902</button></div></div>
    {rows}</div></section>'''
def make():
    h=read('harness');a=read('allocation')
    state=[v for v in h['risks'].values()]
    assert [len(v['pairs'])for v in state]==[146,116,12]
    rows=[[g['id'],esc(g['title']),g['paths'],g['cores'],esc(g['constraint'])]for g in a['groups']if g['kind']in ('copper','dock')]
    lead=heading('Small batch assembly','Harness and board changes','Use one panel board for the front controls. Keep the remaining wiring in testable sections. The old 154-path arrangement is retired.')
    table1=table(['Layout','Cable paths','Conductors','Headers','Possible swaps','Basis'],[
       ['Old layout',154,329,57,146,'Rejected'],
       ['P1 control change',145,302,49,116,'Trial board files'],
       ['Full proposal',74,133,16,12,'Planning only']])
    content=lead+'''<div class="tabs"><a href="#panel">Controls</a><a href="#keys">Try the keys</a><a href="#ports">Headers</a><a href="#kits">Harness groups</a><a href="#batch">Batch counts</a></div>'''+table1+'''
    <p class="warning">The 74 paths include three separate bond or reference leads. The count excludes two local V3 and V4 jumpers outside the old list. No wire length, crimp, insulation or harness has build approval.</p>'''+control()+keys()+contacts(h)+f'''
    <section id="kits"><div class="eyebrow">04 &nbsp; / &nbsp; Layout proposal</div><h2>Keep the harnesses separate</h2>
    <p>Divide 71 paths into nine work groups and 38 sections. Keep the protective earth lead, frame bond and GB1 signal reference in three separate sections. A work group can contain several cables and plugs. Never combine circuits only to lower the count.</p>
    <div class="stacks">{branches(h,a)}</div>
    <details class="card"><summary>Which 80 paths would move to boards?</summary>
    <p>C01 has trial artwork. The other changes need circuit review, placement, routing and independent checks. Keep sensitive inputs away from heater and AC wiring. Keep each return with its circuit.</p>
    {table(['ID','Destination','Paths','Cores','Constraint'],rows)}
    {math(r'154-(64+16)=74\qquad 329-(163+33)=133')}
    <p>Board copper would replace 64 paths. Direct board contacts would replace 16. This removes 51.9% of the original paths and 59.6% of their conductors.</p>
    </details></section>
    <section class="split notes" id="batch"><div><h2>Plan the batches</h2>{batches(h)}
    <p>Use a unit number and matching end labels. Each path needs two identifiers. The trial produced 2,960 unique end labels for 20 units. These counts exclude the proposed board contacts.</p></div>
    <div><h2>Test the schedule</h2><p>The schedule rejected eight injected data errors. These included a missing branch, a duplicate and a changed mate. Physical testing still needs a suitable fixture, point-to-point and short checks, key engagement and mechanical support.</p>
    <p><a href="evidence/harness.csv">Harness schedule</a> · <a href="evidence/routes.csv">Original path comparison</a> · <a href="evidence/harness.json">Checks and shared pins</a></p>
    <p>Keep the <a href="../../mechanical/compact/loom/index.html#decision">old wiring view</a> for comparison only.</p></div></section>'''
    return system('harness','Harness study',content,{'CW':'Clockwise end of a control. CCW means the counterclockwise end.',
        'Wiper':'The moving contact inside a control.','Core':'One conductor inside a cable.','Header':'The connector attached to the board.',
        'Key':'A physical feature intended to stop a wrong connection. The guide model only tests the pattern.',
        'Path':'One record in the earlier wiring study. One path can include several conductors.',
        'Net':'Points that share an electrical connection.','PE':'Protective earth. It needs its own reliable chassis connection.',
        'GB1':'The designated signal reference connection to the chassis.'},
         '<script defer src="evidence/keydata.js"></script><script defer src="reader/keydemo.js"></script>')
