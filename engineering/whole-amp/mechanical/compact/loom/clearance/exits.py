"""Validate both cabinet exits of a cable. Treat pin breakouts separately."""
def pads(s):
    k,n,b=s['host'],s['port'],list(s['area'])
    if k=='split':
        if b[1]==b[4]:return [(1,1,b[1])]
        return [(0,-1 if b[0]==333. else 1,b[0])]
    if k=='Main':
        return [(1,-1,122.4)]
    if k=='Power':
        return [(2,1,365.725 if n=='J1109'else 346.725)]
    if k=='T05':
        return [(1,1,145.6)]
    if k=='reverb':
        return [(1,1,95.6)]
    if k=='controls':return [(2,-1,b[2])]
    if k=='tabs':return [(0,-1,b[0]),(1,1,b[4])]
    if k=='tank':return [(1,1,b[4]),(0,-1,b[0])if n=='red'else (0,1,b[3])]
    if k in ('V5','V6','V12','V34'):return [(2,1,b[5])]
    faces=[]
    for j in range(3):
        for sg in (-1,1):
            if j==1 and sg==1 and b[4]==149 and k in 'IEC break jack exp foot in send return S3 SW1 SW2 SW3 expr'.split():continue
            if k=='selector'and j==1 and sg==1:continue
            faces.append((j,sg,b[j if sg==-1 else j+3]))
    return faces


def exit_at(side,point,radius,code):
    a,d=code
    planes=[z for j,sg,z in pads(side)if a==j and d==sg]
    assert len(planes)==1 and abs(planes[0]-point[a])<1.e-6,(side,code,point)
    b=side['area']
    for j in range(3):
        if j==a:continue
        width=b[j+3]-b[j]
        # At a connector this is a center to fan out. Individual pins and
        # backing spaces remain separate. Fully inset the J1102 exit.
        edge=min(radius,(.49 if side['host']=='split' else .20)*width)
        assert b[j]+edge-1.e-6<=point[j]<=b[j+3]-edge+1.e-6,(side,point,j)
    return dict(axis=a,side=d,host=side['host'],port=side['port'],
                point=list(map(float,point)),pins=side['pins'])
