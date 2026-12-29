"""Render a contact record from the verified map. Do not replace measured entries."""
from html import escape as esc
from collections import Counter
from pinlist import E,R,HERE,read,evaluate,json
from verify import check


def table(names,rows):
    head='<tr>'+''.join('<th>'+v+'</th>' for v in names)+'</tr>'
    body='\n'.join('<tr>'+''.join('<td>'+str(x)+'</td>' for x in row)+'</tr>' for row in rows)
    return '<div class="wires"><table><thead>'+head+'</thead><tbody>'+body+'</tbody></table></div>'


def port_tables(d):
    g=d['interfaces']
    groups=[
        ('Tube sockets and signal leads',list('V1 V2 V3 V4 M-in M-ref M-fb M-grid M-feed M-coil'.split())),
        ('Panel controls',[f'RV{i}' for i in range(1,10)]),
        ('Power, bias, and reference branches',[x for x in g if x.startswith(('P-','C-'))]),
        ('Inter-board and effects wiring',[x for x in g if x.startswith(('JM','JR'))]),
        ('Auxiliary and low-voltage controls',[x for x in g if x.startswith('JC')]),
        ('Screen monitoring and bias protection',[x for x in g if x.startswith('JP')])]
    assert sorted(x for _,ids in groups for x in ids)==sorted(g)
    out=[]
    for title,ids in groups:
        rows=[]
        for k in ids:
            v=g[k]
            state='Study' if v['assigned_in_study'] else 'Proposed'
            name='<strong>'+esc(k)+'</strong> · '+esc(v['type'])+'<br>'+state
            if v['role']!='Match by numbered pin.':name+='<br><small>'+esc(v['role'])+'</small>'
            lines=[]
            for i,(label,node,end) in enumerate(zip(v['labels'],v['contacts'],v['far_ends'],strict=True),1):
                source=esc(label)+' · ' if label else ''
                lines.append(f'<li>{source}<strong>{esc(node)}</strong> · {esc(end)}</li>')
            rows.append([name,'<ol>'+''.join(lines)+'</ol>'])
        out.append('<details><summary>'+title+' · '+str(len(ids))+' interfaces</summary>'+
                   table(['Interface','Slot, drawing contact, net, and destination'],rows)+'</details>')
    return '\n'.join(out)


def families(d):
    count=Counter(v['type'] for v in d['interfaces'].values())
    rows=[]
    for name,(n,h,p,c,r,w,links) in sorted(d['families'].items()):
        assert count[name]
        sources=' · '.join(f'<a href="{esc(url,quote=True)}">Source {i}</a>' for i,url in enumerate(links,1))
        rows.append([f'<strong>{name}</strong><br>{n} positions<br>{count[name]} interfaces',
            esc(h)+'<br>'+esc(p)+'<br>'+esc(c),esc(r)+' '+esc(w)+'<br>'+sources])
    return table(['Type','Header, plug, and contact','Check'],rows)


def generate():
    q=check()
    d=read(E/'wire-map.json')
    assert json.loads(json.dumps(evaluate()))==d
    o=d['original_labels']
    original=table(['Old label','Signal','Proposed group and slot','Trace'],[
        [key,esc(v['net']),(' · '.join(map(str,v['proposed'])) if v['proposed'] else 'No wire'),esc(v['destination'])]
        for key,v in sorted(o.items())])
    risks=d['possible_swaps']
    swaps=table(['Same housing trial','Pairs','Different pin assignments','Block'],[
        [family,n,sum(x['different_net_order'] for x in risks if x['type']==family),
            sum(x['block'] for x in risks if x['type']==family)] for family,n in sorted(d['swap_count'].items())])
    pairs=table(['Type','First','Second','Action'],[
        [x['type'],x['first'],x['second'],('Block · ' if x['block'] else 'Verify · ')+x['finding']]
        for x in sorted(risks,key=lambda r:(r['type'],r['first'],r['second']))])
    mains=table(['Selector','Closed pairs in the static model'],[
        [str(v)+' V',', '.join(f'{i}–{j}' for i,j in a)] for v,a in q['ratings']['selector_pairs'].items()])
    copper=table(['Area','One way','Pair at 80 °C','Left for connections','Drop in copper at 3.1815 A'],[
        [f"{x['area_mm2']:.1f} mm²",f"{x['one_way_m']:.2f} m",f"{x['hot_pair_mohm']:.2f} mΩ",
         f"{x['remaining_heater_mohm']:.2f} mΩ",f"{x['voltage_drop_mV_at_3p1815_A']:.2f} mV"]
        for x in q['wire']['heater_pairs']])
    source=(HERE/'report.template').read_text()
    for k,v in dict(ports=port_tables(d),families=families(d),legacy=original,swaps=swaps,swaplist=pairs,mains=mains,copper=copper).items():
        tag='%%'+k+'%%'
        assert source.count(tag)==1
        source=source.replace(tag,v)
    assert '%%' not in source
    (R/'harness.html').write_text(source)
    print(len(d['interfaces']),'interfaces and',len(risks),'same-size pairs')


if __name__=='__main__':generate()
