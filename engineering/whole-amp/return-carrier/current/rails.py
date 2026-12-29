"""Store the two filled net matrices. Keep the large coefficient tables in the simulation cache."""
import cables as base
from cables import *
import rail_grid
import gc


def compute(name,folder,h,thin,check):
    b,_,_=build(thin)
    record=basis([__file__,rail_grid.__file__],thin)
    group,a=rail_grid.response(b,name,h)
    record['groups'][name]=group
    k=f"rail-{name}-{'thin' if thin else 'nominal'}-{round(h*1000)}"
    folder.mkdir(parents=True,exist_ok=True)
    base.E=folder
    save(k,record,{name:a},check)
    base.E=E
    # Publish the small receipt after the work file exists. Use the native board hash.
    saved=read(folder/(k+'.json'))
    assert saved['board']==sha(BOARD)
    if h<=.08:
        p=E/(k+'.json')
        if check:assert read(p)==saved
        else:p.write_bytes((folder/p.name).read_bytes())
    print('rails.py done',k,flush=True)


if __name__=='__main__':
    directory=Path(sys.argv[1])/'carrier-current'
    for tag in sys.argv[2:]:
        if tag=='--check':continue
        key,width,grid=tag.split(':')
        assert width in ('thin','nominal')
        compute(key,directory,int(grid)/1000,width=='thin','--check'in sys.argv)
        gc.collect()
