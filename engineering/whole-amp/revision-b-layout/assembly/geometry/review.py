"""Save KiCad review boards. Preserve all electrical geometry in the four source layouts."""
import os,sys,json,re,shutil,wx,pcbnew as k
from pathlib import Path
from native import SOURCES,extract,xy,mm,rect
from registry import REVIEW,PKG,registry
from references import OUT,digest
from collections import defaultdict
KEY={'main':'Main_B','power':'PowerControl_B','reverb':'Reverb_B','return':'T05_Return'}
SIDE={'F':k.F_SilkS,'B':k.B_SilkS}
def vec(x,y):return k.VECTOR2I(int(round(1e6*x)),int(round(1e6*y)))
def label(text,side,x,y,angle,height=1,weight=.16,width=.81):
    text.SetVisible(True)
    text.SetLayer(SIDE[side])
    text.SetMirrored(side=='B')
    text.SetTextSize(vec(width,height))
    text.SetTextThickness(int(round(weight*1e6)))
    text.SetTextAngleDegrees(angle)
    text.SetHorizJustify(0)
    text.SetVertJustify(0)
    text.SetPosition(vec(x,y))
def locks(board):
    out=defaultdict(list)
    # Keep the original polarity, orientation and voltage marks.
    elements=list(board.GetDrawings())+[ob for p in board.GetFootprints()for ob in p.GraphicalItems()]
    for ob in elements:
        if ob.GetLayer()not in SIDE.values():continue
        side='F' if ob.GetLayer()==k.F_SilkS else 'B'
        if isinstance(ob,k.PCB_TEXT) and not ob.IsVisible():continue
        if isinstance(ob,k.PCB_SHAPE) and ob.GetShape()==k.SHAPE_T_SEGMENT:
            out[side].append(['line',xy(ob.GetStart()),xy(ob.GetEnd()),mm(ob.GetWidth())])
        else:
            out[side].append(['box',rect(ob.GetBoundingBox()),ob.GetText() if isinstance(ob,k.PCB_TEXT)else ''])
    return out
def dimensions(board):
    result={}
    for p in board.GetFootprints():
        ref=p.Reference()
        source=[round(x,4)for x in xy(ref.GetPosition())]
        label(ref,'F',*source,0)
        result[p.GetReference()]=[xy(ref.GetBoundingBox().GetSize()),*xy(ref.GetPosition())]
    return dict(dimensions=result,locks=locks(board))
def link(p,r):
    models=p.Models()
    if r['kind']=='library':return
    models.clear()
    if r['omit']:return
    shape=k.FP_3DMODEL()
    shape.m_Filename='${KIPRJMOD}/../packages/'+r['file']
    shape.m_Offset.x=r['shift'][0]
    shape.m_Offset.y=r['shift'][1]
    shape.m_Show=True
    models.push_back(shape)
def mask(file):
    text=file.read_text()
    # The stack color is a visual finish. Leave the mask expansion and thickness untouched.
    text,n=re.subn(r'(\(type "(?:Top|Bottom) Solder Mask"\))(?:(?:\s+\(color "[^"]+"\)))?',r'\1\n\t\t\t\t(color "Blue")',text)
    text=re.sub(r'(\(type "(?:Top|Bottom) Silk Screen"\))(?:(?:\s+\(color "[^"]+"\)))?',r'\1\n\t\t\t\t(color "White")',text)
    file.write_text(text)
    return n
def update(name,board,positions,legend):
    for fp in board.GetFootprints():
        ref=fp.GetReference()
        link(fp,positions[(name,ref)])
        if (name,ref)==('reverb','R605'):
            # Keep both landing pads and the single external part in the schedule.
            assert positions[(name,ref)]['omit']=='External load'
            fp.SetAttributes(fp.GetAttributes()|k.FP_EXCLUDE_FROM_POS_FILES)
            assert fp.IsExcludedFromPosFiles()
        if ref in legend.get('refs',{}):label(fp.Reference(),*legend['refs'][ref])
    for msg in legend.get('messages',[]):
        txt=k.PCB_TEXT(board)
        txt.SetText(msg[0])
        label(txt,*msg[1:])
        board.Add(txt)
def verify(name,path,original,positions,legend):
    result=extract(name,path)
    for field in ('outline','limits','layers','thickness','vias'):
        assert original[field]==result[field],(name,field)
    loaded=0
    for ref,p in result['parts'].items():
        old=original['parts'][ref]
        for field in ['xy','angle','back','fp','value','pads','dnp']:
            assert old[field]==p[field],(name,ref,field)
        r=positions[(name,ref)]
        if r['omit']:
            assert not p['models']
            continue
        m,=p['models']
        assert m['file'].endswith(r['file']) and m['scale']==[1]*3 and m['rotation']==[0]*3 and m['offset']==r['shift']+[0],(name,ref,m,r)
        if r['kind']=='library':assert m['available']
        else:assert Path(m['file'].replace('${KIPRJMOD}',str(path.parent))).is_file()
        loaded+=1
    return dict(models=loaded,sha256=digest(path),file=path.name,footprints=len(result['parts']),
        references={ref:v['legend']for ref,v in result['parts'].items()})
def work(mode):
    data,rows,_=registry()
    positions={(r['board'],r['ref']):r for r in rows}
    marks=json.loads((OUT/'marks.json').read_text()) if mode=='--save' else {}
    outputs={}
    for name,source in SOURCES.items():
        assert digest(source)==data[name]['sha256']
        board=k.LoadBoard(str(source))
        if mode=='--dims':
            outputs[name]=dimensions(board)
            print('Label sizes',name,len(outputs[name]['dimensions']))
            continue
        path=REVIEW/(KEY[name]+'.kicad_pcb')
        update(name,board,positions,marks.get(name,{}))
        assert k.SaveBoard(str(path),board)
        count=mask(path)
        for suffix in ('.kicad_pro','.kicad_dru'):
            item=source.with_suffix(suffix)
            if item.exists():shutil.copyfile(item,path.with_suffix(suffix))
        outputs[name]=verify(name,path,data[name],positions,marks.get(name,{}))
        print('Verified',name,outputs[name]['models'],'parts,',count,'mask colors.',flush=True)
        assert digest(source)==data[name]['sha256']
    key='silk_input'if mode=='--dims'else 'boards'
    (OUT/(key+'.json')).write_text(json.dumps(outputs,separators=(',',':'),sort_keys=True)+'\n')
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in (['--dims'],['--link'],['--save'])
    app=wx.App(False)
    work(sys.argv[1])
