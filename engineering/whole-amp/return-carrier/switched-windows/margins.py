"""Summarize FX_RETURN voltage margins without assuming steady state."""
import numpy as np

COUNT=720
START=14
HZ=20000
PERIOD=5


def segment(values,lo,hi,i,j):
    assert 1<=i<=j<=len(values) and lo<hi
    data=values[i-1:j]
    margins=np.minimum(data-lo,hi-data)
    n=int(margins.argmin())
    return dict(first=i,last=j,cycles=j-i+1,inside=int((margins>=0).sum()),
        below=int((data<lo).sum()),above=int((data>hi).sum()),
        minimum_Vpk=float(data.min()),maximum_Vpk=float(data.max()),
        minimum_margin_V=float(margins[n]),limiting_cycle=i+n,
        side='low' if data[n]-lo<hi-data[n]else 'high')


def describe(rows,limits,khz):
    v=np.asarray([r['value_Vpk'] for r in rows])
    lo,hi=limits
    assert v.shape==(COUNT,) and np.all(np.isfinite(v))
    assert abs(khz*1000*PERIOD/HZ-round(khz*1000*PERIOD/HZ))<1.e-10
    assert list(range(1,COUNT+1))==[r['cycle']for r in rows]
    assert max(abs(min(x-lo,hi-x)-r['margin_V'])for x,r in zip(v,rows,strict=True))<1.e-12
    limits_by_cycle=dict(startup=segment(v,lo,hi,1,START-1),
        early=segment(v,lo,hi,START,18),after_start=segment(v,lo,hi,START,COUNT),
        after_early=segment(v,lo,hi,19,COUNT),common=segment(v,lo,hi,18,COUNT),
        previous=segment(v,lo,hi,711,715),last=segment(v,lo,hi,716,720))
    a=v[-2*PERIOD:-PERIOD]
    b=v[-PERIOD:]
    diff=b-a
    ph=np.array([complex(x['real'],x['imaginary'])for x in rows])
    assert np.allclose(abs(ph),v,rtol=0.,atol=1.e-10)
    report=dict(by_cycle=limits_by_cycle,phase_repeat_cycles=PERIOD,
           tail_step_V=diff.tolist(),largest_tail_step_V=float(abs(diff).max()),
           mean_tail_step_V=float(diff.mean()),last_Vpk=float(v[-1]),
           last_vector_step_V=float(abs(ph[-PERIOD:]-ph[-2*PERIOD:-PERIOD]).max()),
           changed_from_18_V=float(v[-1]-v[17]),limits_Vpk=list(limits),
           inside_after_start=limits_by_cycle['after_start']['inside']==COUNT-START+1)
    return report


def compare_summary(rows,windows,limits,khz,averaged,short):
    out=describe(rows,limits,khz)
    for end,item in zip((18,715,720),windows,strict=True):
        values=[r['value_Vpk']for r in rows[end-5:end]]
        read=item['reading']
        assert read['end_cycle']==end and read['start_cycle']==end-4
        np.testing.assert_allclose(read['levels_Vpk'],values,atol=1.e-10,rtol=0.)
        assert abs(read['minimum_margin_V']-min(r['margin_V']for r in rows[end-5:end]))<1.e-10
    early=np.asarray(windows[0]['reading']['levels_Vpk'])
    out['largest_short_change_V']=float(np.max(abs(early-short)))
    out['averaged_indices']=[dict(cycle=r['cycle'],averaged_Vpk=r['peak_V'],
         switched_minus_averaged_V=rows[r['cycle']-1]['value_Vpk']-r['peak_V'])
         for r in averaged if r['cycle'] in (18,715,716,717,718,719,720)]
    assert out['averaged_indices'][0]['cycle']==18 and out['averaged_indices'][-1]['cycle']==COUNT
    out['copper_tail_step_W']=windows[2]['moments']['board_series_W']-windows[1]['moments']['board_series_W']
    out['output_tail_step_W']=windows[2]['reading']['watts']['output_W']-windows[1]['reading']['watts']['output_W']
    return out
