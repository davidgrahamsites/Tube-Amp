"""Keep stack thickness explicit in the board file for KiCad and local copper studies."""
import re
from math import fsum

# Nominal study geometry, mm, excluding both solder masks. No laminate or stack order issued.
CORES={4:[.19,1.01,.19],6:[.155,.270,.470,.270,.155],8:[.12,.20,.18,.25,.18,.20,.12]}


def parameters(n):
    returns=[]
    for i in range(n):
        layer=['F.Cu',*[f'In{j}.Cu' for j in range(1,n-1)],'B.Cu'][i]
        returns.append((layer,'copper',.07 if i in (0,n-1) else .035))
        if i<n-1:
            returns.append(('dielectric '+str(i+1),'prepreg' if i%2==0 else 'core',CORES[n][i]))
    assert abs(fsum(t for l,k,t in returns)-1.60)<1e-8
    return returns


def record(path,n):
    src=path.read_text()
    assert '(stackup' not in src and src.count('(setup\n')==1
    lines=['(stackup','(layer "F.SilkS" (type "Top Silk Screen"))','(layer "F.Paste" (type "Top Solder Paste"))',
      '(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))']
    for name,kind,t in parameters(n):
        mat='' if kind=='copper' else ' (material "FR4")'
        lines.append(f'(layer "{name}" (type "{kind}") (thickness {t:g}){mat})')
    lines.extend(['(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))',
      '(layer "B.Paste" (type "Bottom Solder Paste"))','(layer "B.SilkS" (type "Bottom Silk Screen"))',
      '(copper_finish "None")','(dielectric_constraints no)',')'])
    path.write_text(src.replace('(setup\n','(setup\n\t\t'+'\n\t\t\t'.join(lines)+'\n'))
