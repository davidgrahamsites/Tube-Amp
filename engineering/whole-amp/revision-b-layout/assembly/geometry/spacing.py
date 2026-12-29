"""Try moving Q201 toward the empty strip to the right. Preserve the three original nets."""
import math
def move(text,dx):
    assert math.isclose(8*dx,round(dx*8)) and 0<dx<=2
    t=text
    n=323.5+dx;end=47-dx
    def once(a,b):
        nonlocal t
        assert t.count(a)==1,(a,t.count(a))
        t=t.replace(a,b)
    once('(at 323.55 37.46 -90)',f'(at {323.55+dx:g} 37.46 -90)')
    # Keep the verified print center and the unaltered board legend.
    once('(at -3.714 -0.95 0)',f'(at -3.714 {dx-.95:g} 0)')
    for y in (37.5,40):
        once(f'(end 323.5 {y})',f'(end {n:g} {y})')
    # Split one 45 degree line. Join to the existing vertical leg early.
    before='(segment\n\t\t(start 323.5 42.5)\n\t\t(end 328 47)'
    short=before.replace('(end 328 47)',f'(end {n:g} 42.5)')
    new=short+'\n\t\t(width 0.35)\n\t\t(layer "In1.Cu")\n\t\t(net "GND")\n\t\t(uuid "178b7bd9-45e6-445e-a025-0dfb36a357d9")\n\t)\n\t'
    once(before,new+f'(segment\n\t\t(start {n:g} 42.5)\n\t\t(end 328 {end:g})')
    once('(start 328 47)',f'(start 328 {end:g})')
    return t

def route(raw,dx=1.25):
    """Resume the same In2 line at Y=49 past Q201. Keep its layer and width."""
    text=move(raw,dx)
    old='(segment\n\t\t(start 331.5 37.25)\n\t\t(end 299.375 69.375)'
    def section(a,b,id):
        return ('(segment\n\t\t(start '+a+')\n\t\t(end '+b+')\n\t\t(width 0.8)\n\t\t(layer "In2.Cu")\n\t\t(net "+15V")\n\t\t(uuid "'+id+'")\n\t)\n\t')
    assert text.count(old)==1
    start=section('331.5 39.375','321.875 49','ca41f6c6-ebae-4814-83ba-5b275ffb1672')
    bridge=section('321.875 49','319.75 49','aacff730-a321-42df-a6ae-ef1cf2f4d1c4')
    text=text.replace(old,start+bridge+old.replace('331.5 37.25','319.75 49'))
    assert text.count('(end 331.5 37.25)')==1
    return text.replace('(end 331.5 37.25)','(end 331.5 39.375)')

OFFSET=1.25
def study():
    raw_x=323.55
    right=315.42+3.96/2+7.86/2
    before=round(raw_x-2.1-right,4)
    after=round(before+OFFSET,4)
    assert before==.12 and after==1.37
    # Compare the pad center to the two long 45 degree centerlines.
    distance=lambda x,intercept:abs(intercept-(x+42.54))/math.sqrt(2)
    raw=distance(raw_x,368.75)
    with_move=distance(raw_x+OFFSET,368.75)
    detour=distance(raw_x+OFFSET,370.875)
    assert with_move<1.35<raw<detour
    return dict(reference='Q201',header='J1112',original=[raw_x,37.46],trial=[raw_x+OFFSET,37.46],dx=OFFSET,
               changed=['DUMP_GATE','DUMP_D','GND','+15V'],net_changes=[],original_gap=before,new_gap=after,
               old_trace_axis=raw,shifted_trace_axis=with_move,revised_trace_axis=detour,
               original_width=.8,new_width=.8,added_15v_length=2*2.125-2.125*math.sqrt(2),
               note='P1 only. Keep the reference untouched. The old +15 V line crossed the relocated ground pad. Move two bends on In2 and return to the original centerline at (319.75, 49). Check the TO-220 stack and JST retention by hand.',
               approved=False)
def update(coords,dx=OFFSET):
    return [round(a+dx,6)if i in (0,3)else a for i,a in enumerate(coords)]
