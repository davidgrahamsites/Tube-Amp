"""Define the editable assembly tree and its visible and hidden fit gauges."""
from cad_geometry import App,Part,V,point,rect,axial,rounded,laminate,sweep,adapter
from geometry import spans
import raceways,speaker


class Scene:
    def __init__(self,doc):
        self.doc=doc
        self.groups={}
        self.styles={}
        self.shapes={}

    def add(self,key,label,shape,shade,alpha=0,show=True):
        if key not in self.groups:
            group=self.doc.addObject('App::Part','Fit')
            group.Label=key
            group.addProperty('App::PropertyString','Role','Review')
            group.Role='Space check only. Do not fabricate.'
            self.groups[key]=group
        obj=self.doc.addObject('Part::Feature','Volume')
        obj.Label=f'{key} · {label}'
        obj.Shape=shape
        obj.addProperty('App::PropertyString','FitGroup','Review')
        obj.FitGroup=key
        obj.addProperty('App::PropertyBool','GaugeVisible','Review')
        obj.GaugeVisible=show
        obj.Visibility=show
        self.groups[key].addObject(obj)
        self.styles[obj.Name]=(shade,alpha,show)
        self.shapes[obj.Name]=key
        assert shape.isValid() and shape.Volume>0,(key,label)

def baffle(scene,cfg,res,plan):
    spec=cfg['speaker']
    x,z=spec['axis']
    # The plate is a 2 mm reference behind the measured opening. Its actual thickness is open.
    face=rect([0,-2,0,467,0,383]).cut(axial(x,z,135,-5,1))
    scene.add('Baffle','270 mm opening reference',face,'frame',77)
    for n,side in enumerate(plan['rails']):
        scene.add('Baffle','Rear rail '+str(n+1),rect(side),'frame',65)
    scene.add('Speaker','Stepped ring and radial slots',adapter(spec,res['adapter']),'aluminum')
    rings=speaker.steps(spec)
    for i,(r,a,b) in enumerate(rings):
        tag='8FE200 body limit '+str(i+1)
        scene.add('Speaker',tag,axial(x,z,r,a,b),'motor' if i>=6 else 'steel')
    scene.add('Speaker','Terminal space',rect(res['speaker']['terminal']),'contact',55)
    for label,((u,v),(r,a,b)) in speaker.fixings(spec).items():
        scene.add('Speaker',label+' fastener allowance',axial(u,v,r,a,b),'detail',10)


def laminated(scene,plan,report):
    for key,board in plan['boards'].items():
        scene.add(key,'Laminate with center marks',laminate(board),'board')
        for name,box in board['ports'].items():
            scene.add(key,name+' plug and turn space',rect(box),'contact',65)
        for name,box in board.get('cans',{}).items():
            scene.add(key,name,rounded(box),'detail')
        for name,box in board.get('film',{}).items():
            scene.add(key,name,rect(box),'power')
    for name,box in report['top']['sinks']['blocks'].items():
        scene.add('fins',name+' heat sink envelope',rect(box),'heat')

def panel(scene,plan,cfg,res):
    center=cfg['panel']['pilot']['center']
    # The nose plane is fixed. Do not add the knob projection to inside height.
    x,y,w,h=cfg['panel']['opening']
    outline=rect([x,y,381,x+w,y+h,383])
    for ref,(u,v) in plan['panel']['shafts'].items():
        hole=Part.makeCylinder(3.6,4,point([u,v,380]))
        outline=outline.cut(hole)
        scene.add('controls',ref+' center',Part.makeCylinder(3,14,point([u,v,369])),'steel')
    u,v=center
    outside=Part.makeCylinder(8.5,2,point([u,v,381]))
    scene.add('controls','Top plate limit',outline.cut(outside),'panel')
    scene.add('controls','Pilot lens limit',outside,'accent')
    scene.add('controls','Pilot holder space',rounded(res['pilot']['holder']),'control')
    for name,item in res['panel']['parts'].items():
        box=item['box']
        if name in ['in','foot','send','return','jack','exp']:
            scene.add(name,'Jack body limit',rect(box),'audio',33)
            scene.add(name,'Plug axis',axial(*item['center'],3.2,box[1],box[4]),'detail')
        else:
            scene.add(name,cfg['assemblies'][name]['label'],rect(box),'panel')

def equipment(scene,p,cfg,res):
    components=res['components']
    for name,t in components['valves']['parts'].items():
        group=t['group']
        b=t['glass']
        scene.add(group,name+' glass limit',rounded(b),'tube',26)
        plate=Part.makeCylinder(t['diameter']/2,t['socket_stack'],point(t['axis']))
        scene.add(group,name+' base stack',plate,'socket')
    for key,items in components['pilots']['positions'].items():
        for label,b in items.items():
            scene.add(key,label,rect(b),'heat' if label.startswith('R') else 'control')
    for key,body in components['body']['parts'].items():
        size=body['block']
        solid=rect(size)
        if key in ('c1','c2','hd1','hd2','r605'):
            dims=spans(size)
            solid=rounded(size,dims.index(max(dims)))
        shade='power' if key in ['T1','L1','FX','AUX'] else 'steel' if key=='OT' else 'detail'
        scene.add(key,cfg['assemblies'][key]['label'],solid,shade)
    for key,m in res['charge']['parts'].items():
        scene.add(key,cfg['assemblies'][key]['label'],rect(m['block']),'relay' if key.startswith('kt') else 'heat')

def build(doc,plan,cfg,results,paths):
    scene=Scene(doc)
    baffle(scene,cfg,results,plan)
    laminated(scene,plan,results)
    panel(scene,plan,cfg,results)
    equipment(scene,plan,cfg,results)
    for i,b in enumerate(plan['pieces']['LRS']):
        if i==0:
            scene.add('LRS','240A size limit',rect(b),'steel')
        else:
            scene.add('LRS','Terminal cover '+str(i),rect(b),'guard',60)
    for key,b in plan['boxes'].items():
        if key not in scene.groups:
            shade='audio' if key in ['T05','tank','expbrd'] else ('relay' if key in ['K1','K2'] else 'control')
            scene.add(key,cfg['assemblies'][key]['label'],rect(b),shade,12)
        for i,v in enumerate(plan['pieces'][key]):
            scene.add(key,'Fit gauge '+str(i+1),rect(v),'hint',80,False)
    for label,(spans_,r,_)in raceways.paths(paths).items():
        scene.add('Trunks',label+' space',sweep(spans_,r),'wire' if label=='AC' else 'accent' if label in ('PE','FG') else 'detail' if label.startswith('H') else 'returnwire')
    assert set(plan['pieces']).issubset(scene.groups)
    doc.recompute()
    return scene
