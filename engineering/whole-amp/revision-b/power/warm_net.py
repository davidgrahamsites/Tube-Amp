"""Rebuild the seven warm operating points. Keep all vendor files outside the project."""
import json
import re
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import models as m
import check_grid_bias_hold as hold
import check_mable_rated_speaker as rated
import check_mable_parallel_rating as parallel
from check_heater_array_rated_output import with_array
from check_residual_rated import monitor_load
from return_pedal_reference import fixture_hash


def vendor_models(folder):
    names = ('sic','US1G','BAV199','us1m','tlv')
    expected=json.loads((m.SIM/'mable-parallel-108-rating.json').read_text())['vendor_model_sha256']
    paths=tuple(str((folder/f).resolve()) for f in names)
    for name,path in zip(('SiC','US1G','BAV199','US1M','TLV9152'),paths):
        assert m.sha256(Path(path).read_bytes()).hexdigest()==expected[name], name
    return paths


def assemblies(folder):
    files=vendor_models(folder)
    print('warm_net.py | KiCad XML netlist in scratch only',flush=True)
    with TemporaryDirectory() as temp:
        xml=str(Path(temp)/'source.xml')
        subprocess.run([hold.baseline.amp.loop.CLI, 'sch','export','netlist','--format','kicadxml',
                        '-o',xml,str(hold.baseline.amp.BOARD)],check=True,capture_output=True)
        bases=hold.build_bases(files[:4],xml)
    results={}
    for v,source in sorted(bases.items()):
        divided=with_array(source,100000/3)
        full=parallel.install_parallel_supply(rated.networks(files,divided)['mable'])
        results[v]=full
    # 235.4 V is a 50 Hz run on the 220 V setting. Use the 242 V hot
    # winding and initial guesses. Require settling before reading any data.
    peak=235.4*2**.5
    results[235.4]=m.replace_card(results[242],'Vline',
                                f'Vline line 0 DC {-peak} SIN(0 {peak} 50 0 0 -90)')
    return results


def protected(deck, held_uF=8., guard=True):
    # Retain the screen-catch branch, including its original current observation.
    deck=m.clamp(deck,25.4)
    if guard:
        deck=deck.replace('Dcatch guard b_main DI_US1M\n',
                         'Dcatch guard b_main DI_US1M\nDspare guard b_main DI_US1M\n')
        assert deck.count('Dspare guard')==1
    # Use the separate reserve branch. Keep both blocking junctions for
    # the disabled independent startup source and five proof channel loads.
    load=monitor_load()
    load='\n'.join(l for l in load.splitlines() if not l.startswith('R440a') and not l.startswith('R440b'))+'\n'
    for n in ('b_main','b_screen','screen_limited','screen_mon','b_pre','b_early'):
        for lane in 'ab':
            load+=f'Rmon_{lane}_{n} {n} proof_ref 12.02meg\n'
    if held_uF:
        deck=hold.network(deck,(0.,2.09e6,20.)).replace('Dhold bias_grid bias_out hvrect','Dhold bias_grid bias_out DI_BAV199')
        load+=f'Rbranch bias_grid hold_cap 100k\nChold hold_cap 0 {held_uF:g}u\n'
    else:
        load+='Rnohold hold_cap 0 1k\n'
    # Control normal input and wet gain explicitly. A local full-wet control
    # presents the existing buffer with a 100 kΩ input shunt. Tank pickup is zero.
    deck=m.replace_card(deck,'R609')
    deck=m.replace_card(deck,'RWT','Rwet_on wettop wetw 1')
    deck=m.replace_card(deck,'RWB','Rwet_load wetw 0 100k')
    deck=parallel.change(deck,'R5 CL_P1 CL_TONE 100000.0','R5 tone_feed CL_TONE 100000.0')
    deck=parallel.change(deck,'C2 CL_P1 CL_TREBLE_TOP 2.5e-10','C2 tone_feed CL_TREBLE_TOP 250p')
    load+='Cblock CL_P1 tone_feed 680n\nRreturn tone_feed 0 10meg\n'
    assert deck.count('\n.end\n')==1
    deck=deck.replace('\n.end\n','\n'+load+'.end\n')
    init=rated.one_line(deck,'.ic ')
    new=re.sub(r' v\(mid\)=\S+','',init)
    seed=float(re.search(r'v\(bias_out\)=(\S+)',init)[1])
    if held_uF:
        new+=f' v(bias_grid)={seed+.6} v(hold_cap)={seed+1.0}'
    deck=deck.replace(init+'\n',new+'\n')
    return deck


if __name__=='__main__':
    import sys
    folder=Path(sys.argv[1])
    for v,d in assemblies(folder).items():
        p=protected(d)
        print(v,len(p),fixture_hash(p))
        (folder/f'warm-{v}.cir').write_text(p)
        (folder/f'basis-{v}.cir').write_text(d)
