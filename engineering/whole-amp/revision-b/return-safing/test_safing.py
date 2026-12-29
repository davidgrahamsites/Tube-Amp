"""Compare independent nodal and time solutions against the saved trial. Offline only."""
import math
import itertools
import unittest
import numpy as np
import records
import population
import fitted
import loading
import resistor_fit

DATA=records.read(records.D/'evidence/limits.json')
FITS,LEVELS,LIMITS,BRANCHES,_=records.carrier()


def nodal_pin(f,params,r):
    """Solve all five unknowns in one matrix, including the common return."""
    y=np.zeros((5,5),complex)
    b=np.zeros(5,complex)
    def add(i,j,v):
        y[i,i]+=v
        if j is None:return
        y[j,j]+=v
        y[i,j]-=v
        y[j,i]-=v
    s=2j*math.pi*f
    add(4,None,1/r)
    for i,(ri,c,rs,cp,rf,rp) in enumerate(params):
        add(2*i,None,s*c)
        add(2*i,2*i+1,1/rs)
        add(2*i,4,1/rf)
        add(2*i+1,4,1/rp)
        add(2*i+1,None,1/ri+s*cp)
    b[0]=s*params[0][1]
    result=np.linalg.solve(y,b)
    return result[1]-result[3]


def check_reference(f,parts,board,shunt=math.inf,cap=0.,front=0.,load=None):
    """Direct four-node solution with an independent five-node terminal load."""
    x=list(parts)
    x[3]=x[3]*shunt/(x[3]+shunt) if shunt<math.inf else x[3]
    links=fitted.matrix(BRANCHES[board])
    vec=np.array([0,0,1,-1])
    links+=cap*np.outer(vec,vec)
    raw=fitted.solve(f,x,links,np.zeros(1),front,load is not None,np.zeros((1,5)))[0]
    if load is None:
        return abs(raw*x[7]/(499+x[7]+1/(2j*math.pi*f*x[8])))
    params=[(x[7],x[8],load[0],load[1]*1e-12,4.7e6,4.7e6)]*2
    return abs(raw*nodal_pin(f,params,17280.))


class SafingTests(unittest.TestCase):
    def test_seal_and_unreleased(self):
        for key in ('hardware_verified','operation_authorized','release','order','quote'):
            self.assertFalse(DATA[key])
        for name,h in DATA['sources'].items():
            self.assertEqual(records.digest(records.W/name),h)
        self.assertEqual(sum(DATA['part_count'].values()),11)
        self.assertEqual(len(records.read(records.D/'evidence/offers.json')['rows']),16)

    def test_reserve_ode(self):
        # Integrate from initial charge to the end of the hold, with independent current terms.
        p=DATA['power']['amplifier']
        for row in [p['worst'],*p['failures']]:
            dt=row['drain_time_s']/2048
            def slope(x):
                return (2e-6-x/22220.-x/row['shunt_ohm'])/(row['C2_uF']*1e-6)
            v=8.1
            for _ in range(2048):
                a=slope(v)
                b=slope(v+dt*a/2)
                c=slope(v+dt*b/2)
                d=slope(v+dt*c)
                v+=(a+2*b+2*c+d)*dt/6
            self.assertAlmostEqual(v,row['end_V'],places=10)
        self.assertTrue(p['worst']['pass_50mV'])
        self.assertTrue(all(not t['pass_50mV'] for t in p['failures']))

    def test_pin_boundaries(self):
        a=DATA['charge']
        self.assertTrue(a['isolated']['screen'])
        self.assertEqual([r['screen'] for r in a['exceptions']],[False,False,False,True,True])
        self.assertTrue(a['unpowered']['pass_static'])
        self.assertFalse(a['U1_cases'][-1]['pass_static'])
        self.assertFalse(a['U1_cases'][1]['pass_static'])
        self.assertGreater(a['enable']['leak_floor_V'],a['enable']['requested_match_V'])
        b=DATA['bias']
        self.assertEqual([r['under_48']for r in b['front']],[True,False])
        self.assertTrue(b['accepted']['initial_8V1'])
        self.assertFalse(b['stress'][0]['initial_8V1'])
        self.assertGreater(b['overlap']['remaining_to_4V7_V'],0)
        self.assertLess(b['overlap']['remaining_to_4V7_V'],.018)
        for p in a['isolated']['PARK_V']:
            for leak,c in itertools.product((12.5e-9,-12.5e-9),(4.465e6,4.935e6)):
                rest=p+leak*c
                self.assertGreaterEqual(rest-60/440,a['isolated']['pin_V'][0]-1e-11)
                self.assertLessEqual(rest+60/440,a['isolated']['pin_V'][1]+1e-11)

    def test_five_node_input(self):
        for f,i,j in itertools.product((20.,1000.,20000.),(0,1),(0,1)):
            terms=[(48000.,1.35e-6,494.01,440e-12,4.465e6,4.935e6),
                   (72000.,1.65e-6,516.49,500e-12,4.935e6,4.465e6)]
            legs=[terms[i],terms[j]]
            self.assertLess(abs(nodal_pin(f,legs,17280.)-loading.inputs(f,legs,17280.)),1e-12)

    def test_four_node_elimination(self):
        cold,hot=population.grid()
        for f,b,side in itertools.product((20.,1000.,20000.),fitted.BOARDS,(0,1)):
            links=fitted.matrix(BRANCHES[b])
            x=cold[::37]+side*hot[::17][:len(cold[::37])]
            shift=np.linspace(-2,2,len(x))
            fast=population.ports(f,x,links,shift,.7*side)
            exact=[fitted.solve(f,row,links,np.array([delta]),.7*side,True,np.zeros((1,5)))[0]
                   for row,delta in zip(x,shift,strict=True)]
            self.assertLess(float(np.max(abs(fast-exact))),1e-12)

    def test_shunt_endpoints(self):
        # Replay all 20 saved limiting combinations with direct node solves.
        a=DATA['alternate']
        cold,drifts=population.grid()
        cold[:,6]=np.where(cold[:,6]<780e-12,782.53,784.47)*1e-12
        self.assertEqual(a['cases'],2621440)
        self.assertEqual(len(a['rows']),20)
        bank=resistor_fit.inventory()
        for row in a['rows']:
            w=row['worst']
            fit=FITS[row['endpoint']]
            i=row['endpoint']
            sign=1-2*i
            base=('heavier','lighter')[i]
            before=check_reference(1000,fit['corner']['before'],base)
            final=check_reference(20000,fit['corner']['after'],base)
            selected=sum(1/sum(1/r for r in pair)for pair in w['groups'])
            self.assertAlmostEqual(selected,w['used_ohm'])
            self.assertAlmostEqual(selected,min(bank,key=lambda v:abs(v-w['fitted_ohm'])))
            x=cold[w['initial_index']]
            r=499*(1+sign*.01)
            c=470*(1+sign*.02)+100*(1-i)
            z=selected*(1+sign*.01)
            ci=check_reference(1000,x,row['board'],z,row['land_pF'],.7*i,(r+i*12.5,c))
            ch=check_reference(20000,x+drifts[w['drift_index']],row['board'],z*(1+sign*.006),
                 row['land_pF'],.7*(1-i),(r*(1+sign*.0015)+(1-i)*12.5,c*(1+sign*.0018)))
            target_gain=(1+46000/fit['initial_leg_ohm'])*before*(1-sign*.0005)/ci
            u=46000/(target_gain-1)-9100
            sh=next(t for t in population.SHUNTS if 100<1/(1/u-1/(t*.999))<4000)
            true=[]
            for s in [sh*.999,sh*1.001]:
                wiper=(1/(1/u-1/s))*(1+sign*.006)+sign*57.75
                eff=1/(1/wiper+1/(s*(1+sign*.0015)))
                gain=1+fit['rf_ohm']/(9100*(1+sign*.0006)+eff)
                true.append(LEVELS[i]*ch/final*gain/(1+fit['rf_ohm']/fit['final_leg_ohm']))
            exact=(min,max)[i](true)
            self.assertAlmostEqual(exact,w['level'],places=8)
            self.assertGreater((exact-LIMITS[i])*sign,.144)

    def test_rejected_fits(self):
        s=DATA['selection']
        self.assertEqual(s['full']['cases'],1310720)
        for x in s['fixed'][-4:]:
            self.assertFalse(x['passing_delta_pF'])
            self.assertLess(max(x['margin_mV']),0)
        self.assertLess(s['summary'][4]['low_high_mV'][1],0)


if __name__=='__main__':unittest.main()
