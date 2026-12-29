"""Prepare the three side-entry PH lands in the P1 trial library. Preserve the mating face."""
from pathlib import Path
import os, re, hashlib
from definition import PH, CAD, design
ROOT=Path(os.environ.get('KICAD10_FOOTPRINT_DIR','/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'))
STOCK=ROOT/'Connector_JST.pretty'/(PH+'.kicad_mod')

def adjust(src,undo=False):
    rules=[('(size 1.2 1.75)','(size 1.39 1.75)',3),('(width 0.12)','(width 0.15)',19),
        ('-0.86 ','-0.98 ',3),('4.86 ','4.98 ',1)]
    # Only move the two short ends of the printed housing outline.
    for before,after,n in rules:
        if undo:before,after=after,before
        assert src.count(before)==n,(before,src.count(before),n)
        src=src.replace(before,after)
    assert src.count('(drill 0.75)')==3
    return src

def footprint():
    s=STOCK.read_text()
    assert all(t['drill']==.75 and t['diam']==1.39 for t in design()['J902']['pads'])
    return adjust(s)

def native(s,undo=False):
    a=s.index('(property "Reference" "J902"')
    start=s.rindex('\t(footprint ',0,a)
    end=s.index('\n\t)',a)
    src=s[start:end]
    original='"Connector_JST:'+PH+'"'
    target='"Renegade_P1:'+PH+'"'
    if undo:original,target=target,original
    assert src.count(original)==1
    return s[:start]+adjust(src,undo).replace(original,target)+s[end:]
