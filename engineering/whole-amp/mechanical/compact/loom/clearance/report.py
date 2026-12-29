"""Write replayable wire results and a short list of gaps under 5 mm."""
import argparse,csv,io,json
from audit import audit
from surfaces import E


def export(rows):
    out=io.StringIO(newline='')
    writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def summary(data):
    def name(end):
        return end['port']+(' / '+' '.join(map(str,end['pins']))if end['pins'] else '')
    result=[]
    for k,p in data['flexible'].items():
        a,b=p['ends']
        result.append(dict(route=k,group=p['group'],wires=p['leads'],start=name(a),finish=name(b),
            OD_mm=round(p['outside_mm'],3),path_mm=round(p['upper_mm'],4),
            bend_limit_mm=round(p['need_mm'],4),bend_mm=round(p['bend_mm'],4),
            next_to=p['near'],gap_mm=round(p['min_mm'],5),cut_allowed='NO'))
    return result


def run(write):
    data,close=audit()
    outcomes={'routes.json':json.dumps(data,sort_keys=True,indent=1,allow_nan=False)+'\n',
              'close-pairs.csv':export(close),'flexible.csv':export(summary(data))}
    for k,s in outcomes.items():
        if write:(E/k).write_text(s)
        assert (E/k).read_text()==s,k
    print(len(data['flexible']),data['spans'],data['minimum_body_mm'],data['minimum_bend_ratio'])
    print(data['paired'])


if __name__=='__main__':
    assert __debug__
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save',action='store_true')
    run(parser.parse_args().save)
