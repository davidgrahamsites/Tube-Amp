"""Apply the unchanged 25 W definition and report separate opening comparisons."""
from pathlib import Path
import sys
import steady,conditions
from divider import ph,STORE,SEQUENCE,FALSE,save
OHMS=SEQUENCE/'evidence/reduced.json'
R=ph.read(OHMS)['circuit']['base']['ohms']
from steady import rating

def values(row):
    last=row['last_four_100ms'][-1]
    readings=last['winding_rms_A']
    assert set(readings)=={'bias_tap','outer_HT_A','HT_B'}
    loss=sum(readings[name]**2*R[key]for name,key in
        (('bias_tap','Rt'),('outer_HT_A','Ra'),('HT_B','Rb')))
    return dict(winding_mean_W=loss,fundamental_W=rating.power(row),distortion_pct=last['distortion_pct'],
          total_AC_W=last['total_AC_W'],winding_rms_A=last['winding_rms_A'],
          package=conditions.package(row),bias=conditions.arm(row),
          last_slow_A=row['steady_winding_sensor']['final']['slow_A'],
          last_fast_A=row['steady_winding_sensor']['final']['fast_A'])

def assemble(archive,candidate):
    old=[values(x)for x in archive]
    new=[values(d['rating'])for d in candidate]
    pairs=[]
    for a,b,row,source in zip(old,new,candidate,archive,strict=True):
        assert row['rating']['input_mVpk']==source['input_mVpk']
        assert row['rating']['initial_slow_nodes_V']==source['initial_slow_nodes_V']
        assert row['rating']['steps_per_cycle']==source['steps_per_cycle']
        for k,p in row['current'].items():
            assert p['bounds']['open_A']+1.e-10>=max(p['actual_A'])
        pairs.append(dict(steps=source['steps_per_cycle'],before=a,after=b,
            output_change_W=b['fundamental_W']-a['fundamental_W'],
            feed_reduction_A=a['package']['feed_mean_A']-b['package']['feed_mean_A'],
            winding_reduction_A=a['winding_rms_A']['bias_tap']-b['winding_rms_A']['bias_tap'],
            opening_comparison={k:dict(bounds=p['bounds'],flags=p['flags'],initial_A=p['actual_A'][0],
                max_100ms_A=max(p['actual_A']),remaining_A=.264-p['bounds']['open_A'])
                for k,p in row['current'].items()}))
    rating_check=rating.assess(*[d['rating']for d in candidate])
    direct_error=abs(25-new[1]['fundamental_W'])+abs(new[0]['fundamental_W']-new[1]['fundamental_W'])+max(
        abs(d['rating']['last_four_100ms'][-2]['power_W']-q['fundamental_W'])
        for q,d in zip(new,candidate,strict=True))
    assert abs(direct_error-rating_check['upper_error_W'])<1.e-12
    assert rating_check['meets_25W']==(direct_error<=.025)
    return dict(pairs=pairs,prior_rating=rating.assess(*archive),trial_rating=rating_check,
         any_opening_or_current_flag=any(r['flags']for row in pairs for r in row['opening_comparison'].values()))

def run(root):
    paths=[STORE/f'rated-{n}.json'for n in (128,256)]
    rows=[ph.read(p)for p in paths]
    for n,r in zip((128,256),rows,strict=True):steady.check(root,r,n)
    files=paths+[Path(__file__),Path(conditions.__file__),Path(rating.__file__),steady.PREV,OHMS]
    out=dict(**FALSE,inputs={f.name:ph.sha(f)for f in files},
        **assemble(steady.OLD['runs'][-2:],rows))
    for q in out['pairs']:
        print(q['steps'],q['after']['fundamental_W'],q['opening_comparison']['CB349'],
              q['feed_reduction_A'],q['winding_reduction_A'])
    print(out['trial_rating'])
    return out

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    save('pair.json',run(Path(sys.argv[1])),'--check'in sys.argv)
