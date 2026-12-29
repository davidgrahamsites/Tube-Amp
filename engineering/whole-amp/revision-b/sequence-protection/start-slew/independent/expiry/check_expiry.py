"""Audit circuit identity, timing origins, branch failures, startup and leakage."""
import hashlib,json,sys
import trial as x
import pilot,challenge,markers
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(k):return x.g.read(x.E/(k+'.json'))
def lanes(k):
    return sorted(load(k+'-0')+load(k+'-1'),key=lambda r:r['index'])
def group(rows,k):return [r for r in rows if r['group']==k]
def peak(rows,k):return max(r[k]for r in rows)
def span(a):return [min(a),max(a)]
def power(rb):
    p=6*121/(rb*.95)
    v=x.g.RUN['raw24_fall_V'][0]
    return dict(load_W=p,minimum_A=p/(.7*v),spare_W=.015*v-p/.7,
                at18V508_A=p/(.7*18.508106),after_extra_buffer_W=18.508106*(.015-.00065)-p/.7,
                after_receiver_logic_W=18.508106*(.015-.002143)-p/.7)
def results():
    a,b,c,d=load('pilot'),lanes('replay'),lanes('challenge'),load('markers')
    rows=a+b+c+d
    starts=load('initial')
    errors=[]
    for key,original in [('pilot',a),('replay',b),('challenge',c),('markers',d)]:
        for r,ic in zip(original,starts[key],strict=True):
            assert ic['sha256']==r['sha256'] and ic['requested_V']==r['case']['initial']
            assert ic['index']==r.get('index') and ic['case']==r['group']
            assert ic['error_V']==ic['first_V']-ic['requested_V'] and abs(ic['error_V'])<.001
            errors.append(abs(ic['error_V']))
    assert list(map(len,[a,b,c,d]))==[5,71,53,8]
    for records,gen in [(a,pilot.cases),(b,x.plans),(c,challenge.cases),(d,markers.cases)]:
        for i,(r,(tag,p)) in enumerate(zip(records,gen(),strict=True)):
            assert r.get('index',i)==i and r['group']==tag and r['case']==p
            net=x.build(p)
            assert hashlib.sha256(net.encode()).hexdigest()==r['sha256']
            assert net.count('Sreceive')==2 and net.count('SexA ')==net.count('SexB ')==1
            assert abs(r['end_s']-p['ms']*1e-3)<1e-10
            assert r['step_s']<=p.get('ns',100)*1e-9+1e-12 and abs(r['charge_error_C'])<1e-9
            assert r['ports']['balance_A']<2e-6 and r['ports']['dark_error_A']<1e-12
            assert r['refresh_peak_A']<=11/47+1e-6
            assert max(r['refresh_each_A'])<=11/94+1e-6
            if p['force']:
                assert r['max_enable_late_V']>.99
            for n,leg in enumerate('AB'):
                if x.faulted(p,'failed',leg):assert r['branch_A'][n]<1e-9
    # Keep the adverse actions visible. The successful restart has a separate pre-arm check.
    failed=[b[i]for i in (51,52,53,66,68,69)]
    for r in failed:
        assert r['channel_us']is None and r['drive_V']>10
        if r['case']['event']=='rise':assert r['rail_V']>313
    assert b[66]['latch_V']>.95 and all(r['latch_V']<.05 for r in failed if r is not b[66])
    allowed=[a[3],*b[10:18],c[51],*group(c,'power')]
    blocked=[*b[60:65],c[52]]
    assert all(r['latch_V']>.95 and r['drive_V']>2 and r['min_bias_V']>5.1 for r in allowed)
    assert all(r['latch_V']<.01 and r['drive_V']<.1 for r in blocked)
    assert b[10]['drive_V']>9 and b[57]['drive_V']>8 and b[57]['latch_V']>.95
    assert max(b[57]['restart_gate_V'])<.1 and b[58]['drive_V']<.1 and b[59]['drive_V']<.1
    assert b[57]['restart_gate_V']==c[47]['restart_gate_V'] or abs(b[57]['restart_gate_V'][1]-c[47]['drive_V'])<1e-4
    exclude={id(r)for r in failed+allowed+blocked+[b[57]]}
    timed=[r for r in rows if id(r) not in exclude]
    def duration(r):
        if r['group']in('current','empty','missing'):return r['channel_us']-100
        return r['delay_us']
    for r in timed:
        assert r['latch_V']<.05 and r['drive_V']<.1 and duration(r)>0
        assert abs(r['ports']['opening']['channel_A'])<100e-6
        assert r['ports']['after150']['time_us']>=r['channel_us']+149.99
    late=[r for r in timed if duration(r)>150]
    assert late==[a[2],a[4],*b[2:6]]
    assert abs(b[55]['delay_us']-b[8]['delay_us'])<.1
    assert abs(b[70]['delay_us']-b[41]['delay_us'])<.1
    assert abs(d[0]['delay_us']-c[36]['delay_us'])<.1
    for r in (b[0],b[1],b[6],b[7],b[8],b[9]):
        assert max(r['branch_A'])>.01
        assert min(r['link_us'])>194 and max(r['link_us'])<196
    selected=[r for r in timed if r['case'].get('rb',4700)==4700 and r['case']['delay_us']==5]
    def supervisor(us):
        return [r for r in selected if r['case']['event']=='guard' and r['case']['supervisor_us']==us]
    qualified,stress=supervisor(10),supervisor(90)
    assert peak(stress,'delay_us')<150 and peak(qualified,'delay_us')<70
    assert d[0]['datum_us']<d[0]['channel_us'] and d[3]['datum_us']is None
    assert all(r['rail_V']<300 for r in timed)
    ports=[r['ports']for r in selected if r not in late]
    measured=[r for r in selected if r['trip_us'] and r['case'].get('od',.020)==.020]
    assert peak(measured,'rail_V')<297.4
    result=dict(hardware_verified=False,simulations=len(rows),start_checks=len(errors),maximum_start_error_V=max(errors),control_failures=len(failed),
        blocked_starts=len(blocked),healthy_starts=len(allowed),restart=1,
        timing_checked=len(timed),late=len(late),in_time=len(timed)-len(late),
        qualified_count=len(qualified),stress_count=len(stress),
        qualified_us=peak(qualified,'delay_us'),stress_us=peak(stress,'delay_us'),
        current_fault_us=max(duration(r)for r in c[29:35]),gap_us=duration(c[48]),
        feedback_voltage_20mV_V=peak(measured,'rail_V'),feedback_delay_20mV_us=peak(measured,'delay_us'),
        tracking_datum_to_open_us=d[0]['channel_us']-d[0]['datum_us'],
        maximum_on_time_energy_J=max(r['energy_J']for r in selected if r not in late),
        tracking_static_to_open_us=d[0]['channel_us']-d[0]['static_us'],
        tracking_full_to_open_us=d[0]['channel_us']-d[0]['full_us'],
        power={str(rb):power(rb)for rb in (4700,4300,4020,3900)},
        largest_load_W=peak(b[10:18],'receiver_W'),weak_bias_V=min(r['min_bias_V']for r in b[10:18]),
        initial_peak_A=peak(rows,'refresh_peak_A'),peak_each_A=max(max(r['refresh_each_A'])for r in rows),
        port_at_open_A=span([r['opening']['total_A']for r in ports]),
        port_after150_A=span([r['after150']['total_A']for r in ports]),
        maximum_current_error_A=max(r['ports']['balance_A']for r in rows),
        maximum_charge_error_C=max(abs(r['charge_error_C'])for r in rows),
        peak_shunt_A=max(max(r['branch_A']) for r in rows),peak_combined_A=peak(rows,'sum_A'),
        maximum_resistor_J=max(max(r['pulse_J']) for r in rows))
    result['sha256']={str(f.relative_to(x.D.parents[1])):sha(f)for f in
        [*sorted(x.D.glob('*.py')),*sorted(f for f in x.E.glob('*.json')if f.name!='summary.json'),
         x.twin.pair.HERE/'pair.py',x.g.HERE/'guard_trial.py']}
    return result
if __name__=='__main__':
    out=results()
    if sys.argv[1:]==['--record']:
        (x.E/'summary.json').write_text(json.dumps(out,allow_nan=False,indent=2)+'\n')
    assert out==load('summary')
    print(json.dumps({k:v for k,v in out.items() if k!='sha256'},indent=2))
