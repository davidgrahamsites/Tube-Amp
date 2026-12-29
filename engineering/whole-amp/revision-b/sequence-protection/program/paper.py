"""Write the reproducible paper checks without launching a transient or a network request."""
from pathlib import Path
import sys
import divider
from divider import save,STORE,ph,FALSE
import rails,stack,widebody,conditions,discharge,china,nodes

def main(check):
    captured=ph.read(STORE/'china.json')
    china.check(captured)
    assert all(x['product']['hasStockNow']=='yes'for x in captured['offers'])
    modules=(divider,rails,stack,widebody,conditions,discharge,china,nodes)
    files=[Path(m.__file__)for m in modules]+[Path(__file__),STORE/'china.json']
    hashes={p.name:ph.sha(p)for p in files}
    chip=stack.run()
    nodal=nodes.check(chip)
    comp=rails.run()
    limits=conditions.run()
    assert comp['reduction_A']>limits['needed_DC_estimate_A']
    for name,doc in (
        ('setting',dict(rails=comp,original=limits,resistors={k:list(v) for k,v in stack.PACKAGES.items()})),
        ('chip',dict(parts=chip,independent=nodal)),
        ('wire',dict(parts=widebody.run())),
        ('tail',dict(analysis=discharge.run()))):
        save(name+'.json',dict(**FALSE,inputs=hashes,**doc),check)
        print('Checked',name)
    print(nodal)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    main('--check'in sys.argv)
