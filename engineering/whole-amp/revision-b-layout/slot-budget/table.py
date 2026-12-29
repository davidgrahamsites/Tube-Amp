"""List the fixed local copper pairs in the published Disk drawing, sorted by spare gap."""
import csv
import io
import json
import sys
from variant import D,L,TRIAL,p
import reserve


def record():
    saved=json.loads((D/'disk.json').read_bytes())
    path=L/'slot-review'/p.NAME
    assert p.sha(path)==saved['hashes']['.kicad_pcb']
    board=p.load_board(path)
    rows=reserve.pair_inventory(p.levels(path),list(p.features(board)),TRIAL,details=True)
    assert len(rows)==saved['checked']['air_surface']['pairs']
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--write'])
    data=record()
    output=D/'pairs.csv'
    if sys.argv[1:]==['--write']:output.write_text(data)
    assert output.read_text()==data
    print('table.py',len(data.splitlines())-1,'fixed pairs')
