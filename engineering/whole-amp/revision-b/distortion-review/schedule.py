"""Bound the 1 kHz reference and the drive sweep on the same 8 ohm load."""
CLEAN=(.5,1.,2.,3.3,4.,6.,8.,10.,11.026,12.,15.,20.)
DRIVE=(.03,.07,.13,.22,.26,.40,.60,.72,.80,1.,1.35)
STEPS=(128,256)
LONG=(('clean',11.026),('drive',.72))

def tests():
    for end,channel,levels in [(.05,'clean',CLEAN),(.05,'drive',DRIVE)]:
        for level in levels:
            for step in STEPS:
                yield channel,level,step,end
    for channel,level in LONG:
        for step in STEPS:
            yield channel,level,step,.30
