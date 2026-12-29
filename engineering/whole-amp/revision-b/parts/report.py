"""Publish the part check from the register. Preserve the old board fields in every export."""
from html import escape as e
from inventory import write,R,BASE


def table(head,items,group):
    body=[]
    for row in items:
        if group=='extra':
            main=e(row['id'])+' × '+str(row['count'])+'<br>'+e(row['purpose'])
            title=row['part']
        else:
            main=e(row['board'])+'<br><strong>'+e(row['ref'])+'</strong>'
            if group=='conflicts':
                main+='<br>Old field<br>'+e(row['board_part'] or row['schematic_part'])
            title=row['trial']
        name=title or {'leave empty':'Leave empty','omit':'Omit','split':'Split into two'}.get(row.get('decision'),'Verify part')
        left='<a href="'+e(row.get('link',row['source']))+'">'+e(name)+'</a>'
        if row.get('rating',row.get('ratings')):
            left+='<br><small>'+e(row.get('rating',row.get('ratings')))+'</small>'
        note=e(row['check'])
        if group=='missing':note=e(row['board_value'])+'<br>'+e(row['footprint'])
        body.append('<tr><td>'+main+'</td><td>'+left+'</td><td>'+note+'</td></tr>')
    return '<table><thead><tr><th>Location</th><th>'+e(head)+'</th><th>'+('Value and old footprint' if group=='missing' else 'Check')+'</th></tr></thead><tbody>\n'+'\n'.join(body)+'</tbody></table>'


def render():
    data=write()
    items=data['positions']
    sections={
        'open':('Decision',[x for x in items if x['old_state']=='holds']),
        'conflicts':('Trial selection',[x for x in items if x['field_status']=='conflict']),
        'other':('Trial selection',[x for x in items if x['old_state']=='listed' and x['field_status']!='conflict' and x['decision']!='review selection']),
        'missing':('Part source',[x for x in items if x['field_status']=='missing']),
        'omit':('Action',[x for x in items if x['decision']=='omit']),
        'extra':('Allocation',data['additional_groups'])}
    doc=(BASE/'parts.template').read_text()
    for tag,(name,rows) in sections.items():
        k='%%'+tag+'%%'
        assert doc.count(k)==1
        doc=doc.replace(k,table(name,rows,tag))
    assert '%%' not in doc
    (R/'parts.html').write_text(doc)
    print({k:len(v[1]) for k,v in sections.items()})


if __name__=='__main__':render()
