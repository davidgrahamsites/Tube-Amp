"""Make a temporary print proof. Change only silkscreen. Never save native CAD."""
import re,collections,subprocess,shutil
from plot import CLI
from films import marks,print_check

def corrected(text,name):
    moves=collections.Counter()
    def item(m):
        src=m[0]
        if '"F.SilkS"' not in src and '"B.SilkS"' not in src:return src
        def thickness(z):
            if 0<float(z[2])<.15:
                moves['heavier_stroke']+=1
                return '('+z[1]+' 0.15)'
            return z[0]
        block=re.sub(r'\((width|thickness) ([\d.]+)\)',thickness,src)
        if src.startswith('\t(gr_text '):
            if '(size 0.94 0.94)' in block or '(size 0.82 0.82)' in block:
                block=re.sub(r'\(size 0\.(?:94|82) 0\.(?:94|82)\)','(size 1 1)',block)
                moves['text_to_one']+=1
            if name=='Main_B' and '(gr_text "1"' in block and '"B.SilkS"' in block and ' 11.585 ' in block:
                moves['pin_one']+=1
                block=block.replace(' 11.585 ',' 11.435 ')
            return block
        if name.startswith('Main') and ref=='C7' and '(fp_rect' in block:
            block=block.replace('-1.15 -4.4','-1.26 -4.4').replace('16.149999 4.4','16.26 4.4')
            moves['C7_outline']+=1
        if name=='Reverb_B' and ref=='C607' and '(fp_rect' in block:
            block=block.replace('-1.12 -3.67','-1.22 -3.67').replace('11.12 3.67','11.22 3.67')
            moves['C607_outline']+=1
        # Keep the outer size of both filled pin dots. Move them clear of the pad.
        if name.startswith('PowerControl_')and '(fp_circle' in block and '(fill yes)'in block:
            if ref=='Q1':
                block=block.replace('-1.65 1.2)','-1.72 1.2)').replace('-1.55 1.2)','-1.645 1.2)')
                moves['Q1_dot']+=1
            if ref=='U3':
                block=block.replace('-0.65 -1.04)','-0.65 -1.1)').replace('-0.45 -1.04)','-0.465 -1.1)')
                moves['U3_dot']+=1
        if name=='Reverb_B'and ref=='JR2' and ' -1.21)'in block:
            block=block.replace(' -1.21)',' -1.28)')
            moves['JR2_outline']+=1
        if name=='T05_Return':
            if ref.startswith('TP') and '(fp_circle' in block:
                block=block.replace('(end 0 0.95)','(end 0 1.03)')
                moves['test_ring']+=1
            if ref=='U5' and '(fp_line' in block:
                block=block.replace('-1.37','-1.52')
                moves['U5_marker']+=1
        return block
    out=[]
    for block in re.split(r'(?m)(?=^\t\(footprint )',text):
        m=re.search(r'\(property "Reference" "([^"]+)"',block)
        ref=m[1]if m else ''
        out.append(re.sub(r'(?ms)^\t\t\(fp_(?:line|rect|arc|circle|poly|text)\s.+?^\t\t\)',item,block))
    out=re.sub(r'(?ms)^\t\(gr_text "([^"]+)"(.*?)^\t\)',item,''.join(out))
    if name=='Panel_P1':assert out==text and not moves
    else:assert moves['heavier_stroke'] and out!=text
    return out,dict(moves)

def proof(path,original,tmp):
    src=tmp/'art'
    src.mkdir(exist_ok=True)
    t,moves=corrected(path.read_text(),path.stem)
    p=src/path.name
    p.write_text(t)
    for suf in ('.kicad_pro','.kicad_dru'):
        other=path.with_suffix(suf)
        if other.exists():shutil.copyfile(other,p.with_suffix(suf))
    d=src/path.stem
    d.mkdir()
    r=subprocess.run([CLI,'pcb','export','gerbers','--no-protel-ext','--precision','6','-l','F.Silkscreen,B.Silkscreen','-o',str(d),str(p)],capture_output=True,text=True)
    if r.returncode:raise RuntimeError(r.stdout+r.stderr)
    assert sorted(a.name for a in d.glob('*.gbr'))==[d.name+'-'+x+'_Silkscreen.gbr'for x in 'BF']
    result={'edits':moves,'pages':{}}
    for side in 'FB':
        data=print_check(d,side,list(marks(original,side+'_Mask')))
        result['pages'][side]=data
    return result
