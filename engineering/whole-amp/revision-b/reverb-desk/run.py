"""Generate or replay the desk evidence. Keep failures and hardware holds explicit."""
import argparse
import copy
import json
from sources import HERE, inspect, inputs, check_ports
from command import validate_chain, wiring, routes
from spring import support, impedance

DEST = HERE/'evidence/results.json'

def changed(parts,ref,pin,value):
    altered = copy.deepcopy(parts)
    altered[ref]['pins'][pin] = value
    return altered

def controls(parts,body,bom):
    bad_cases = {
        'JR7 swaps enable and PWM':lambda:check_ports(changed(changed(parts,'JR7','3','WET_ENABLE'),'JR7','4','WET_PWM')),
        'JR2 joins pickup return':lambda:check_ports(changed(parts,'JR2','2','PICKUP_REF')),
        'U633 fast terminal moved':lambda:validate_chain(changed(parts,'U633','3','LEVEL_SLOW')),
        'U632 low selects ground':lambda:validate_chain(changed(parts,'U632','3','GND')),
        'missing series branch':lambda:support(changed(parts,'R605','2','DRIVER'),body,bom),
        'unrelated replacement':lambda:support(parts,body,dict(bom,mpn='wrong part'))}
    for name,case in bad_cases.items():
        try:
            case()
        except AssertionError:
            continue
        raise AssertionError(name)
    return list(bad_cases)

def run():
    signed = inputs()
    native,parts,body,bom = inspect()
    result = dict(sources=signed,native=native,selector=routes(),command=wiring(parts),
                  R605=support(parts,body,bom),tank=impedance(),
                  rejected_mutations=controls(parts,body,bom),hardware_verified=False,
                  firmware_installed=False,release=False,operation_authorized=False)
    assert inputs()==signed
    return result

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use Python with assertions enabled.')
    parser = argparse.ArgumentParser()
    opt = parser.add_mutually_exclusive_group(required=True)
    opt.add_argument('--check',action='store_true')
    opt.add_argument('--record',action='store_true')
    args = parser.parse_args()
    out = run()
    content = json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+'\n'
    if args.record:
        DEST.write_text(content)
    assert DEST.read_text()==content
    print('KiCad',out['native']['pins'],'pins,',len(out['native']['ports']),'headers,',
          out['selector']['cases'],'selector cases,',len(out['command']['logic']),'line states,',
          sum(c['count'] for c in out['tank']['branches']),'branch checks,',
          len(out['rejected_mutations']),'bad edits detected. Hold.')
