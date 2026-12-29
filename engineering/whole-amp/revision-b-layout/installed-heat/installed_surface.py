"""Run the reservoir surface model on the matched installed boards. Keep its comparison model immutable."""
from pathlib import Path
import sys,importlib.util
from unittest.mock import patch
import installed_response as response
from installed_response import plan,read,sha

HERE=Path(__file__).resolve().parent
L=HERE.parent
SOURCE=L/'board-heat/reservoir.py'
CONTRACT=importlib.util.spec_from_file_location('board_surface_analysis',SOURCE)
calc=importlib.util.module_from_spec(CONTRACT)
CONTRACT.loader.exec_module(calc)


class Installed:
    def __init__(self,label):
        self.target=response.select(label)
        self.label=label

    def stamp(self):
        return plan.stamp(self.target)

    def path_for(self,folder,mode,step,signal,state):
        files=plan.path_for(folder,mode,step,signal,state,self.target)
        record=read(files[0])
        assert record['boards']==self.target.identities()
        item=read(files[0].with_name('reservoir-'+files[0].name[5:]))
        assert item['boards']==record['boards']
        return files


def run(root,label,verify,quick):
    target=Installed(label)
    assert calc.ports is response.ports
    steps=[(1.,'target')]if quick else [(h,mode) for h in calc.STEPS for mode in calc.review.COOLING]
    with patch.multiple(calc,plan=target,test=response):
        normal,split=calc.compute(root,steps)
    def save(file,doc):
        doc.update(boards=target.target.identities(),reader=sha(Path(__file__)),layout=label)
        path=HERE/'evidence'/(label+'-'+file+'.json')
        if not quick:calc.save(path,doc,verify)
    save('reservoir',normal)
    if split is not None:save('reservoir-split',split)
    print('installed_surface.py',label,normal['n'],normal['trials'],split['trials'] if split else 'pilot')


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1])/'board',sys.argv[2],'--check'in sys.argv,'--pilot'in sys.argv)
