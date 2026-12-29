"""Local functional symbols. KiCad 50 mil grid. Keep each case's physical pin numbers."""
from intent_g import LIB,ACTIVE
from devices import eda as ed
import devices
# Each pin name is followed by its function. Rows at equal index share a drawing baseline.
BLOCKS={
 'LM73100':('U','EN/UVLO:i OVLO:i PG:d PGTH:i IN:p OUT:v DVDT:b GND:p IMON:b DNC:n',[5,1,2,4,8],[6,3,7,9,10]),
 'LT3092':('U','SET:b OUT:b IN:p',[3,1],[2]),
 'TPS70933':('U','IN:p GND:p EN:i NC:n OUT:v',[1,3,2],[5,4]),
 'PhotoMOS':('K','LED_A:b LED_K:b NO:b COM:b',[1,2],[4,3]),
 'TLV6700':('U','OUTA:d GND:p INA+:i INB-:i VDD:p OUTB:d',[5,3,4],[1,6,2]),
 'TPS3808G33':('U','~{RESET}:d GND:p ~{MR}:i CT:b SENSE:i VDD:p',[6,5,3],[1,4,2]),
 'BAT54S':('D','A1:b K2:b K1/A2:b',[1,2],[3]),
 'TLV1814':('U','OUT2:o OUT1:o V+:p IN1-:i IN1+:i IN2-:i IN2+:i IN3-:i IN3+:i IN4-:i IN4+:i V-:p OUT4:o OUT3:o',
             [5,4,7,6,9,8,11,10],[2,3,1,None,14,None,13,12]),
 'HCS14':('U','1A:i 1Y:o 2A:i 2Y:o 3A:i 3Y:o GND:p 4Y:o 4A:i 5Y:o 5A:i 6Y:o 6A:i VCC:p',
             [1,3,5,9,11,13,14],[2,4,6,8,10,12,7]),
}
for gate in ('HCS08','HCS32'):
    BLOCKS[gate]=('U','1A:i 1B:i 1Y:o 2A:i 2B:i 2Y:o GND:p 3Y:o 3A:i 3B:i 4Y:o 4A:i 4B:i VCC:p',
            [1,2,4,5,9,10,12,13],[3,14,6,None,8,None,11,7])
STYLE=dict(i='input',b='passive',n='no_connect',p='power_in',v='power_out',o='output',d='open_collector')
URL={k:'https://www.ti.com/lit/ds/symlink/'+v+'.pdf'for k,v in [('LM73100','lm7310'),('TPS70933','tps709'),
     ('TLV1814','tlv1814'),('TLV6700','tlv6700'),('TPS3808G33','tps3808'),('HCS08','sn74hcs08'),
     ('HCS32','sn74hcs32-q1'),('HCS14','sn74hcs14-q1')]}
URL['LT3092']=ACTIVE['U10']


def body(name,land):
    ref,pins,left,right=BLOCKS[name]
    p=pins.split()
    assert sorted(n for n in left+right if n)==list(range(1,len(p)+1))
    w=9 if name!='BAT54S'else 7
    h=max(len(left),len(right))*2+1
    a=devices.scaffold(name,URL.get(name,''),land)
    ed.children(a,'property')[0][2]=ref
    block=['symbol',name+'_1_1',ed.parse(f'(rectangle (start {ed.xy((-w,h))})(end {ed.xy((w,-h))})(stroke (width 0.254)(type default))(fill (type background)))')]
    for side,rows in [(-1,left),(1,right)]:
        for j,n in enumerate(rows):
            if n is None:continue
            label,role=p[n-1].split(':')
            y=2*(len(rows)-1)-4*j
            block.append(ed.parse(f'(pin {STYLE[role]} line (at {ed.xy((side*(w+3),y))} {180 if side==1 else 0})(length 3.81)'
                  f'(name "{label}" {ed.effects(1.22)})(number "{n}" {ed.effects(1.14)}))'))
    a.append(block)
    return a


def write(folder,rows):
    symbols=[devices.op_amp(),devices.bridge()]
    for name in BLOCKS:
        matches=[p for p in rows.values()if p['device']==LIB+':'+name]
        lands={row['footprint']for row in matches}
        assert len(lands)==1,(name,lands)
        for q in matches:
            if name in URL:q['datasheet']=URL[name]
        symbols.append(body(name,lands.pop()))
    devices.write(folder)
    text='(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor")\n'
    text+='\n'.join(ed.serialize(x)for x in symbols)+'\n)\n'
    (folder/(LIB+'.kicad_sym')).write_text(text)
    local={}
    for x in symbols:
        x[1]=LIB+':'+x[1]
        local[x[1]]=x
    return local


def audit(folder,rows):
    syms=write(folder,rows)
    seen=set()
    for r,q in rows.items():
        key=q['device']
        if key in seen:continue
        seen.add(key)
        sym=syms[key] if key in syms else ed.library(key)
        pins={n for i in (1,2,3)for n,_ in ed.pin_positions(sym,i,0,0,0)}
        assert pins==set(q['pins']),(r,key,pins,q['pins'])
        if r[0] in 'QJ' or key in ('Device:D','Device:R','Device:C','Device:L','Connector:TestPoint'):
            print(key,list(ed.pin_positions(sym,1,0,0,0)))
    print('symbols_g.py',len(syms),'local',len(seen),'unique',len(rows),'references')
    return syms


if __name__=='__main__':
    from intent_g import target
    from pathlib import Path
    import sys
    folder=Path(sys.argv[1]).resolve()
    assert folder.name=='carrier-g'
    audit(folder,target()[0])
