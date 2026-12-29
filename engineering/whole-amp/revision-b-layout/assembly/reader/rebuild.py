"""Refresh the local guides and the data behind them. Never publish from this job."""
from base import BASE,E,payload,render_links
from catalog import collect,read,BOARD
import directory,fit,loom,overview,seating,sys,coverage,press

def write(save,path,content):
    if save and (not path.is_file()or path.read_text()!=content):path.write_text(content)
    assert path.read_text()==content,path
def build(save):
    data=collect();key=read('keying')['trials']['goal']
    patterns=dict(design=key['design'],cases=key['test']['cases'],solid=read('witness')['stop_checks'])
    for filename,globalname,object_ in [('finder','Finder',data),('keydata','Key',patterns),('poses','Mates',seating.display())]:
        write(save,E/(filename+'.js'),'window.Renegade'+globalname+'='+payload(object_)+';\n')
    for name,page in [('index',overview.make(data)),('packages',directory.make(data)),('harness',loom.make()),('fit',fit.make()),('coverage',coverage.make(data)),('print',press.make())]:
        write(save,BASE/(name+'.html'),page)
    render_links(BASE/'view/hardware.html',list(read('chassis')['parts']),save)
    render_links(BASE/'view/index.html',['pair']+list(BOARD)[:-1]+[r['view'].split('#')[1]for r in data['rows']if r['board']!='loose'],save)
    print('Reader checks',len(data['rows']),'part records',len(key['test']['cases']),'wrong insertions')
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--save'])
    build('--save'in sys.argv)
