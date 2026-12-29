"""Export 0.5 mm fields with lossless prediction after rounding to 0.01 °C."""
import base64,zlib
import numpy as np


def field(a,face):
    assert a.ndim==2 and np.nanmin(a)>0 and np.nanmax(a)<650 and not np.isinf(a).any()
    assert abs(np.nanmax(a)-face['peak_C'])<.0001
    b=np.where(np.isnan(a),65535,np.rint(100*a)).astype('<u2')
    # Store the first sample in each row, then unsigned differences modulo 65536.
    src=np.column_stack((b[:,:1],np.diff(b,axis=1))).astype('<u2')
    raw=base64.b64encode(zlib.compress(src.tobytes(),6)).decode()
    test=np.frombuffer(zlib.decompress(base64.b64decode(raw)),dtype='<u2').reshape(b.shape)
    verify=test.cumsum(axis=1,dtype=np.uint16)
    assert np.array_equal(verify,b)
    assert np.array_equal(verify==65535,np.isnan(a))
    assert np.nanmax(abs(a-verify.astype(float)/100))<.0051
    return dict(w=b.shape[1],h=b.shape[0],delta=True,raw=raw,peak=face['peak_C'],xy=face['xy_mm'])


def collect(path,doc):
    r=doc['result']
    assert doc['step_mm']==.5 and doc['state']=='nominal'
    out={}
    with np.load(path,allow_pickle=False)as files:
        assert len(files.files)==6
        for tag,b in r['board'].items():
            flow=r['heat_flow'][tag]
            assert flow['tile_mm']==8 and flow['tile_balance_error_W']<1.e-8
            assert len(flow['rows'])==flow['h']*flow['w']
            assert flow['columns']==['east_mean_W','south_mean_W','net_out_W','east_face_W','south_face_W']
            out[tag]={s:field(files[tag+'_'+s],b[s])for s in ['front','back']}
    return out
