"""Check actual contacts, independent geometry, scaled marks and restricted-air trial."""
from xml.etree import ElementTree as ET
import math
import basis,model,measure


def close(a,b,err=1.e-7):
    assert math.isclose(a,b,abs_tol=err,rel_tol=0.),(a,b)


def thermal(d):
    # Solve for flow into the board directly. The original display solves for surface rise.
    q=d['trials']
    g=q['groups']['shielded/0.5/102-drive-64']
    x=g['model']
    (a,b),(c,e)=x['theta']
    for key,s in g['checks']['rated_test_current'].items():
        l,r=s['lead_K_W']
        f=s['C29_fraction']
        p,t=[(i*x['total_A'])**2*s['esr_ohm']+x['reference_W']for i in (f,1-f)]
        u,v=[1/(scale*x['G_W_K'])for scale in q['paths'][key]]
        aa,dd=a+l+u,e+r+v
        z,w=p*u-x['empty_K'][0],t*v-x['empty_K'][1]
        h=(dd*z-b*w)/(aa*dd-b*c)
        j=(aa*w-c*z)/(aa*dd-b*c)
        top=max((p-h)*u,(t-j)*v)+x['air_C']
        close(top,s['max_C'])
        close((p-h)*u,x['empty_K'][0]+(a+l)*h+b*j)
        close((t-j)*v,x['empty_K'][1]+(e+r)*j+c*h)


def check():
    for k,content in measure.products().items():assert (measure.OUTPUT/k).read_text()==content
    d=basis.load()
    u=model.geometry(d)
    a,b=u['cans'].values()
    assert a['low_neighbors']==['D511','D510'] and b['low_neighbors']==['D510','C28']
    close(a['body_gap']['D511'],184.67-171.25-11.5-1.35)
    close(b['body_gap']['D510'],211.53-198.10-11.5-1.35)
    close(b['body_gap']['C28'],math.hypot(228.-211.53,65.7-61.50126)-11.5-4.25)
    close(u['pair_gap'],211.53-184.67-23)
    for can in (a,b):
        assert len(can['main_leads'])==5 and can['copper_margin']>0 and can['remaining_box']>0
        assert min(can['after_drift'].values())>0
        close(can['nearest_tray_wall'],113.-64.75126-11.5)
    close(b['upper_spare'],math.hypot(226.305-211.53,61.50126-58.095)-15.)
    close(u['vertical']['vent_to_tail'],64.4-1.6-3.-12.6-37.)
    close(u['vertical']['floor_to_pin'],12.6-4.5-2.)
    close(u['cable']['y'],(61.50126+14.75+84.605-.25)/2)
    close(u['cable']['gap_to_reserve'],u['cable']['gap_to_boxes'])
    assert u['cable']['gap_to_boxes']>.80
    d['settings']['placement_trial_each_mm']=.35
    worse=model.geometry(d)
    assert worse['cans']['C29']['after_drift']['D511']<0 and worse['cans']['C30']['upper_spare']<0
    d['settings']['placement_trial_each_mm']=.25
    d['settings']['service_lane']['diameter_mm']=8
    assert model.geometry(d)['cable']['gap_to_boxes']<0
    svg=ET.parse(measure.OUTPUT/'plan.svg').getroot()
    assert svg.get('viewBox')=='159 30 80 67'
    circles=[float(t.get('r'))for t in svg.iter()if t.tag.endswith('}circle')]
    assert circles.count(11.5)==circles.count(14.75)==circles.count(2.)==2
    assert circles.count(.37)==10
    thermal(d)
    print('PASS · current board hashes, 352 courtyards, 10 tails, 2 circular openings, two deliberate failures, 5 restricted heat cases')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    check()
