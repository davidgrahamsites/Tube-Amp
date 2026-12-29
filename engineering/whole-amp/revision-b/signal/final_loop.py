"""Run the electrical endpoints for the revised feedback network on the saved idle points."""
from pathlib import Path
import json
import sys
import port_bank
import loop_limits

CHOICES={'C':(270,22,12000,4.7,2200,1),'F':(270,24,12000,4.7,2200,1)}
LINES=['108','120','132','198','220','235.4','242']


def study(folder,lines):
    for line in lines:
        assert line in LINES
        port_bank.build(folder,line)
        out=loop_limits.run(folder,line,CHOICES)
        (folder/('pair-'+line+'.json')).write_text(json.dumps(out,allow_nan=False,separators=(',',':')))


if __name__=='__main__':study(Path(sys.argv[1]),sys.argv[2:] or LINES)
