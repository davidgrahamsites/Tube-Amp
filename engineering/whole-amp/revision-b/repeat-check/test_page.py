"""Compare each displayed result with its source. No browser or file writes."""
from pathlib import Path
from html.parser import HTMLParser
import json


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.current=None
        self.rows={}
        self.selector=[]

    def handle_starttag(self,tag,attrs):
        props=dict(attrs)
        if tag=='tr':
            self.current=props.get('id',props.get('data-limit'))
            if self.current is not None:
                assert self.current not in self.rows
                self.rows[self.current]=(props.get('data-sample'),[])
        if tag=='option':self.selector.append(props['value'])
        if self.current and tag in ('td','th'):self.cell=''

    def handle_endtag(self,tag):
        if tag=='tr':self.current=None
        if self.current and tag in ('td','th'):self.rows[self.current][1].append(self.cell.strip())

    def handle_data(self,text):
        if self.current:self.cell+=text


def check():
    folder=Path(__file__).resolve().parent
    source=json.loads((folder/'results.json').read_text())
    html=Tables()
    html.feed((folder.parent/'repeat-limit.html').read_text())
    html.close()
    keys=[]
    for study in source['cases']:
        key=study['key']
        _,cells=html.rows[key]
        v,ms,_=key.split('-')
        assert cells==[v+' V',format(int(ms),',')]+[f'{v*100:.6f}%'for v in study['equality_gain']]+[
            f"{study['zero_gain_A'][2]*1e3:.5f}"]
        for row in study['rows']:
            index='case-'+key+'-'+row['option']
            keys.append(index)
            numbers,cells=html.rows[index]
            values=[1000*x for x in row['first_three_A']+row['fixed_A']]
            assert numbers.split()==[f'{x:.6f}'for x in values]
            assert cells[1:7]==[f'{x:.3f}'for x in values]
            assert cells[7:]==[str(row[k] or '—') for k in ('first_opening','first_slow')]
    assert html.selector==keys and len(keys)==28 and len(html.rows)==35
    print('28 opening and peak rows, 28 plot records, seven gain boundaries agree.')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run with assertions')
    check()
