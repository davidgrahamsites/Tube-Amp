"""Export only the reviewed power branch drawing. Select the sheet by reference and confirm its content."""
from pathlib import Path
import sys,re,subprocess
from tempfile import TemporaryDirectory
import pitch as p
from trials import E
ROOT=p.L/'early-review'
OUT=E/'filter.svg'


def keep(folder):
    paths=list(folder.glob('*-04*filters.svg'))
    svg,=paths
    text=svg.read_text()
    for r in ['R550','R551','R552','R17','C12','C13','C25','EARLY_A','EARLY_B','B_PRE','B_EARLY']:
        assert r in text,r
    text,n=re.subn(r'<title>SVG Image created as [^<]+</title>','<title>Power and Control · Screen and preamp filters</title>',text)
    assert n==1
    if not OUT.exists():OUT.write_text(text)
    assert OUT.read_text()==text
    print('plot_early.py',p.sha(OUT))


if __name__=='__main__':
    assert __debug__
    doc=p.read(E/'project.json')
    assert p.sha(ROOT/p.SHEET)==doc['candidate'][str(p.SHEET)]
    if '--cache'in sys.argv:keep(Path(sys.argv[1]))
    else:
        with TemporaryDirectory(prefix='power-review-sheets-')as path:
            subprocess.run([sys.argv[1],'sch','export','svg','-o',path,(ROOT/p.BOARD).with_suffix('.kicad_sch')],capture_output=True,check=True)
            keep(Path(path))
