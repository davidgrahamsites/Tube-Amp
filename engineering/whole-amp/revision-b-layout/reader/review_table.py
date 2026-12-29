"""Compare field peaks and part temperatures on the actual grids used in the offline viewer."""
from pathlib import Path
from html import escape
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
VIEW=ROOT/'review-heat.html'
INPUT=ROOT/'evidence/review-fields.js'


def summarize():
    text=INPUT.read_text()
    payload=json.loads(text.removeprefix('window.reviewSet=').removesuffix(';\n'))
    assert not payload['hardware_verified']and not payload['release']and not payload['partial']
    rows=payload['records']
    signals=payload['signalOrder']
    assert len(rows)==4*(len(signals)+2)
    assert sorted(payload['signals'])==sorted(signals)
    def one(s,h,m):
        r,=[v for v in rows if v['signal']==s and v['h']==h and v['mode']==m and v['variant']=='nominal']
        return r
    tables=[]
    summary={}
    for grid in (1.,.5):
        table=[]
        for name in signals:
            a,b=[one(name,grid,m) for m in ('target','shielded')]
            assert a['speaker']==b['speaker'] and a['speaker']['fundamental_W']==b['output']
            assert max(a['junctions'].values())<=97.
            hot=sorted(k for k,v in b['junctions'].items()if v>=97)
            summary.setdefault(name,[]).append(hot)
            def watts(x):
                return '&lt;1 µW'if x<1.e-6 else f'{x:.2f} W'
            def cell(fn):return f'{fn(a):.2f} / {fn(b):.2f}'
            values=[escape(payload['signals'][name]),watts(a['output']),watts(a['speaker']['resistor_W'])]
            values.extend(cell(lambda row:row['boards'][tag]['peak_C'])for tag in ('main','power','reverb'))
            values.extend([cell(lambda row:row['body']['R145']),cell(lambda row:row['film']),
                    cell(lambda row:max(row['junctions'].values())),', '.join(hot)or 'None'])
            table.append('<tr>'+''.join(f'<td>{val}</td>'for val in values)+'</tr>')
        head=['Line and case','Tone','Total 8 Ω','Main, °C','Power, °C','Reverb, °C','R145, °C','C141, °C',
              'Hottest junction, °C','Restricted at 97 °C or above']
        title=f'{grid:g} mm grid'
        tables.append(f'<h3>{title}</h3>\n<div class="wrap" tabindex="0" role="region" aria-label="{title}">'
                +'<table><thead><tr>'+''.join(f'<th>{k}</th>'for k in head)+'</tr></thead><tbody>\n'
                +'\n'.join(table)+'\n</tbody></table></div>')
    assert all(a==b for a,b in summary.values())
    print('review_table.py',len(rows),'solves',sum(bool(v[0])for v in summary.values()),
          'over limit in restricted case',max(abs(v['balance'])for v in rows),'W balance')
    for key,(a,b) in summary.items():
        if a:print(key,*a)
    return '\n'.join(tables)+'\n'


def run(verify):
    text=VIEW.read_text()
    first=text.index('<h2 id="cases">')
    last=text.index('<p>Use the 120 V tap',first)
    result=text[:first]+'''<h2 id="cases">Compare the same loads on both grids</h2>
<p>Read target first and restricted second. Use the 0.5 mm grid for the maps. Read the board peak separately from the R145 body, the C141 film estimate and the hottest regulator junction. The last column applies only to the regulators. Scroll each table to see all columns.</p>
'''+summarize()+text[last:]
    if verify:assert text==result
    else:VIEW.write_text(result)


if __name__=='__main__':run('--check'in sys.argv)
