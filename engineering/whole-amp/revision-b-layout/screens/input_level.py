"""Check warm waveform identities and compare Half Clean with full Clean at each line."""


def check_receipt(d,reference):
    """Use the same applied deck, level and return capacitor as the recorded parent."""
    nominal=d['line_V']==220
    ref=reference['run'] if nominal else reference['runs'][-1]
    mode=d.get('profile','waves')
    scale={'waves':1.,'clean':1.,'quiet':0.,'half':.5,'drive':1.}[mode]
    fixture=ref['applied_deck_sha256']
    assert d['reference_W']==ref['last_four_100ms'][-1]['power_W']
    assert d['drive_mVpk']==ref['input_mVpk']*scale
    assert d['filter_feedback_pF']==(1470 if nominal else 1500)
    if mode!='waves':
        assert d['parent_fixture']==fixture
    assert (d['fixture']==fixture)==(mode in ('waves','clean'))
    ends=[1.1,1.2] if mode=='quiet' else [.8,.9]
    for w,end in zip(d['windows'],ends,strict=True):
        assert abs(w['end_s']-end)<1e-10 and w['span_s']==.1


def pair(h,c):
    """The two windows cover the same elapsed time. A smaller signal changes the operating point."""
    assert h['end_s']==c['end_s']
    result=dict(end_s=h['end_s'])
    for path,key in (('load','resistor_W'),('plate_path','plate_terminal_W'),
                     ('screen_path','screen_terminal_W'),('screen_path','screen_resistor_W')):
        low,full=h[path][key],c[path][key]
        assert full>0 and low>0
        result[key]=dict(half_W=low,clean_W=full,difference_W=low-full,
                         retained_pct=100*low/full)
    return result


def compare(rows,paths):
    """Use the common Clean grid at all lines and retain the same-grid control at 220 V."""
    output={}
    for line in (132,220,242):
        key=f'half-{line}-64'
        full=f'waves-{line}-128'
        h,c=rows[key],rows[full]
        assert h['line_V']==c['line_V']==line
        assert h['filter_pF']==c['filter_pF']
        assert 2*h['drive_mVpk']==c['drive_mVpk']
        assert h['fixture']!=c['fixture']
        def pairs(parent):
            return [pair(a,b) for a,b in zip(paths[key],paths[parent],strict=True)]
        run=dict(clean=full,clean_fixture=c['fixture'],windows=pairs(full))
        if line==220:
            same='clean-220-64'
            assert rows[same]['fixture']==c['fixture']
            run.update(same_grid_clean=same,same_grid_windows=pairs(same))
        output[key]=run
    return output
