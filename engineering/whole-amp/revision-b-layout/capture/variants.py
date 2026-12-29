"""Register exact project lands in local symbol variants. Preserve the installed libraries."""
import re
from fnmatch import fnmatchcase
from hashlib import sha256
from paths import CAD


def variant(row,names,lib):
    rule=re.search(r'(\(property "ki_fp_filters" ")([^"]*)"',row)
    if rule is None:return None
    missing=[]
    for fp in sorted(names):
        if not any(fnmatchcase(fp if ':' in flt else fp.split(':')[1],flt)for flt in rule[2].split()):
            missing.append(fp)
    if not missing:return None
    assert all(not set('*? ') & set(fp) for fp in missing)
    key=row.split('"',2)[1]
    name=key.split(':')[1]
    suffix=sha256((key+str(missing)).encode()).hexdigest()[:8]
    alt=name+'_'+suffix
    line=row[:rule.end(2)]+' '+' '.join(missing)+row[rule.end(2):]
    line=line.replace('(symbol "'+key+'"','(symbol "'+lib+':'+alt+'"',1)
    line=line.replace('(symbol "'+name+'_','(symbol "'+alt+'_')
    return lib+':'+alt,line


def register(board,folder):
    lib='B1_'+board
    definitions={}
    for f in sorted(folder.glob('*.kicad_sch')):
        src=f.read_text().splitlines()
        uses={}
        for row in src:
            if not row.startswith('(symbol (lib_id ') or '(on_board no)' in row:continue
            key=re.search(r'lib_id "([^"]+)"',row)[1]
            fp=re.search(r'\(property "Footprint" "([^"]*)"',row)
            if fp and fp[1]:uses.setdefault(key,set()).add(fp[1])
        mapped={}
        for i,line in enumerate(src):
            if not line.startswith('(symbol "'):continue
            k=line.split('"',2)[1]
            if k not in uses:continue
            v=variant(line,uses[k],lib)
            if not v:continue
            full,src[i]=v
            mapped[k]=full
            raw=src[i].replace('(symbol "'+lib+':','(symbol "',1)
            assert definitions.setdefault(full,raw)==raw
        if mapped:
            for i,row in enumerate(src):
                if row.startswith('(symbol (lib_id '):
                    key=row.split('"',2)[1]
                    if key in mapped:src[i]=row.replace('"'+key+'"','"'+mapped[key]+'"',1)
            f.write_text('\n'.join(src)+'\n')
    fn=lib+'.kicad_sym'
    library=['(kicad_symbol_lib (version 20241209) (generator "renegade_b1")',*definitions.values(),')']
    (CAD/'library'/fn).write_text('\n'.join(library)+'\n')
    tab=folder/'sym-lib-table'
    data=tab.read_text().rstrip()[:-1]+'\n'
    tab.write_text(data+'(lib (name "'+lib+'") (type "KiCad") (uri "$'+'{KIPRJMOD}/../library/'+fn+'") (options "") (descr "B1 exact package variants. Derived from the KiCad and Renegade symbols.")))\n')
