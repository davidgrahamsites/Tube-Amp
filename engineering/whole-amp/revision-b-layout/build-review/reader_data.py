"""Prepare offline reader values from the saved evidence without changing engineering results."""
from reconcile import *
def save(check):
    report=read(E/'inventory.json')
    data=dict(summary=report,positions=table(E/'positions.csv'),tools=table(E/'tool.csv'),pins=table(E/'contacts.csv'),
        profiles=read(E/'profiles.json'),stock=table(E/'cost.csv'))
    raw='window.Fitted='+json.dumps(data,separators=(',',':'),ensure_ascii=False)+';\n'
    file=E/'reader.js'
    if check:assert file.read_text()==raw
    else:file.write_text(raw)
if __name__=='__main__':save('--check'in sys.argv)
