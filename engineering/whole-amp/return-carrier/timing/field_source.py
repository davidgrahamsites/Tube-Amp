"""Small, read-only interface between LoopViz geometry and the separate SPICE process."""
from pathlib import Path
from hashlib import sha256
HERE=Path(__file__).resolve().parent
ANALYSIS=HERE.parent/'revision-c/analysis'
PORTS=('DIV','SUM_LP','LP_IN')
PINS={'DIV':'pad','SUM_LP':'sumlp','LP_IN':'pluslp','ACIN':'acin','GND':'0','EQMID':'eqmid',
      'EQ_OUT':'eq2_out','MID_RAW':'eqref','BENCH_15V':'eqv'}
NODES=tuple(PINS)


def scope():
    files=[HERE/f for f in ('matrix.py','charge.py','copper.py')]
    files.extend([ANALYSIS/'model_c.py',ANALYSIS.parent/'board/T05_Return.kicad_pcb'])
    return {p.name:sha256(p.read_bytes()).hexdigest() for p in files}
