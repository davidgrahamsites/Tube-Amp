"""Compare coupling and harness options at the drive gain and tone controls."""
from itertools import product
from pathlib import Path
import sys
import json
import numpy as np
import budget as b
from budget import f,wire


def rewrite(d,gain=47,common=220,mid=10,leg='both',leak=1.e11):
    """Use nF on film parts and pF at each link. Keep the original tone parts."""
    assert 'R23 DR_CF DR_TONE' in d and 'C15 DR_CF ' in d
    if gain:
        text,=[x for x in d.splitlines() if x.startswith('C8 ')]
        assert text.split()[1:3]==['DR_P1','DR_GAIN_TOP']
        d=d.replace(text,'')
    if common:
        d=d.replace('R23 DR_CF DR_TONE','R23 DR_FEED DR_TONE').replace('C15 DR_CF ','C15 DR_FEED ')
        d+='RDTref DR_FEED 0 10meg\n'
    for tag,ref,a,c,n in [('G','C8','DR_P1','DR_GAIN_TOP',gain),('T','Cdb','DR_CF','DR_FEED',common)]:
        if not n:continue
        u='mid'+tag
        d+=f"""{ref}a {a} {u} {n}n
{ref}b {u} {c} {n}n
R{ref}a {a} {u} {leak}
R{ref}b {u} {c} {leak}
C{tag}mid {u} 0 {mid}p
R{tag}c {u} g{tag}2 11meg
R{tag}d g{tag}2 0 11meg
"""
        if leg=='both' or tag=='T':
            d+=f'R{tag}a {a} g{tag}1 11meg\nR{tag}b g{tag}1 {u} 11meg\n'
    return d
