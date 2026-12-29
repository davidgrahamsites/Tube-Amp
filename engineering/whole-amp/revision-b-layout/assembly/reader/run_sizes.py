"""Count only the four selected P1 files. Bind each quantity to the current panel and Main."""
from base import table,link
from catalog import read

def examples():
    files=read('production')
    applied=read('direct_identity')
    front=read('panel_identity')
    route=read('allocation')
    names=['Main_P1','Panel_P1','PowerControl_P1','Reverb_B']
    assert files['p1']==names
    total=files['files']
    assert applied['panel']==front['sha256']==total['Panel_P1']['board']
    assert applied['trial']==total['Main_P1']['board'] and applied['source']==total['Main_B']['board']
    assert len(applied['contacts'])==13 and len(applied['control_map'])==30
    moved,=[g for g in route['groups']if g['id']=='C01']
    assert len(applied['removed'])==moved['paths']==9
    old_pins=[p['old']for p in applied['control_map']if p['old']]
    assert len(old_pins)==len(set(old_pins))==moved['cores']==27
    assert set(old_pins)=={r+'.'+str(n)for r in applied['removed']for n in (1,2,3)}
    assert {p['control']for p in applied['control_map']if not p['old']}=={'RV602'}
    n=len(names)
    old=route['full']['paths']
    baseline=sum(total[k]['placement']['records']for k in ('Main_B','PowerControl_B','Reverb_B'))
    placed=sum(total[k]['placement']['records']for k in names)
    assert (baseline,placed)==(433,436)
    rows=[]
    for size in (1,5,10,20):
        row=[size,size*n,size*(n-1),size*placed,size*moved['paths'],size*moved['cores'],size*(old-moved['paths'])]
        rows.append([f'{v:,}' for v in row])
    return rows

def section():
    result=table(['Amps','P1 boards','Earlier B1 boards','P1 part positions','Runs removed','Conductors removed','Runs still to resolve'],examples())
    return f'''<section id="quantity"><div class="eyebrow">Assembly planning &nbsp; / &nbsp; One working amp first</div>
    <h2>What does the fourth board buy us?</h2>
    <p>Panel P1 locates all ten controls at the original shaft centers. Nine controls connect to Main through one keyed socket. The reverb control keeps its three-pin lead to the separate reader. This removes nine hand-wired runs per amplifier. The key and alignment still need a physical check.</p>
    {result}
    <p>Count one Main, one control panel, one Power and Control board and one Reverb board per P1 amp. The earlier B1 column is a separate comparison. Do not add the columns. Count no T05 test boards, spares, rejected boards or new protection hardware here.</p>
    <p>P1 has 436 part positions per amp. The earlier set has 433. Moving ten controls to the panel adds positions there. Removing nine old headers and fitting two panel connectors brings the net increase to three positions.</p>
    <p>The last column starts with 154 proposed routes and removes nine. It includes the paths that could become fixed connections later. The selected controls and all cable lengths are still under review. Use the {link('harness.html#batch','separate harness estimates')} only for the longer term proposal.</p>
    <div class="actions">{link('view/index.html#pair','Inspect the socket and blade')}{link('print.html','Check placement counts')}{link('fit.html#seating','See the physical fit holds')}</div></section>'''
