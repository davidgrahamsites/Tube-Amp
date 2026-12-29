"""Rebuild only the specified conductor groups and diode origins in a temporary copy."""
from uuid import uuid5,NAMESPACE_URL
import re
from staging import guard,PCB,CACHE,digest

MOVES={'D510':((198.1,69.12),(198.1,75.0,90)),'D511':((171.25,68.07),(171.375,68.65,97))}
RAW,SCREEN,GROUND='B_RAW','B_SCREEN','GND'
# These are point chains, in mm, on the same foils and widths as the original.
GROUPS=[
 (RAW,3,.9,
  [[(155.625,87),(171.25,71.375),(171.25,68.125),(171.25,66.75),(181.5,56.5)]],
  [[(155.625,87),(171.375,71.25),(171.375,68.65),(171.375,65.5),(175.125,61.75),(176.25,61.75),(181.5,56.5)]]),
 (RAW,3,.9,
  [[(184.625,56.5),(187.75,56.5),(198.125,66.875),(208.5,56.5)],
   [(198.125,69.125),(198.125,66.875)],[(187.4,53.8),(187.4,34.2)]],
  [[(187.4,53.8),(187.4,51.875),(187.4,34.2)],
   [(187.4,51.875),(203.875,51.875),(208.5,56.5)],
   [(176.25,61.75),(176.25,72),(179.25,75),(198.1,75)]]),
 (SCREEN,1,.8,
  [[(166.4,46.6),(171.2,51.4),(171.2,52.8)],[(171.25,52.875),(158.875,65.25),(158.875,71)]],
  [[(166.4,46.6),(169.5,49.7),(169.5,53.5),(158.875,64.125),(158.875,71)]]),
 (SCREEN,5,.8,
  [[(176,52.875),(171.25,52.875)]],
  [[(176,52.875),(170.125,52.875),(169.5,53.5)],[(198.125,53.875),(198.125,59.76)]]),
 (GROUND,1,.35,
  [[(190.25,66.5),(194.5,62.25),(204.75,62.25),(209.25,66.75),(211.25,66.75)]],
  [[(190.25,66.5),(190.5,66.75),(211.25,66.75)]])]


def segments(w,groups=GROUPS):
    for name,layer,width,old,new in groups:
        for points in [old,new][w]:
            for a,b in zip(points,points[1:]):
                dx,dy=[abs(u-v)for u,v in zip(a,b)]
                assert dx+dy and (min(dx,dy)==0 or abs(dx-dy)<1e-6)
                yield name,'In%d.Cu'%layer,float(width),tuple(map(float,a)),tuple(map(float,b))


def key(t):
    a,b=t[-2:]
    return (*t[:-2],*sorted([a,b]))


def render(row):
    net,layer,w,(a,b),(c,d)=row
    uuid=uuid5(NAMESPACE_URL,'renegade/can-offset/'+repr(row))
    return f'''
	(segment
		(start {a} {b})
		(end {c} {d})
		(width {w})
		(layer "{layer}")
		(net "{net}")
		(uuid "{uuid}")
	)'''


def apply(stage,groups=GROUPS,area=None):
    path=stage/PCB
    assert path.resolve().is_relative_to(CACHE) and digest(path)==guard()['board_hash']
    text=path.read_text()
    moved=set()
    def shift(m):
        block=m[0]
        for ref,((a,b),(c,d,angle))in MOVES.items():
            if f'(property "Reference" "{ref}"'not in block:continue
            assert 'UF4007_P15'in block and block.count(f'(at {a} {b} 90)')==1
            moved.add(ref)
            block=block.replace(f'(at {a} {b} 90)',f'(at {c} {d} {angle})',1)
            if angle!=90:
                block,n=re.subn(r'(\(at [\d\.]+ [\d\.]+ )90\)',rf'\g<1>{angle})',block)
                assert n==7
            return block
        return block
    text=re.sub(r'\n\t\(footprint "[\s\S]*?\n\t\)',shift,text)
    assert moved==set(MOVES)
    old={key(q)for q in segments(0,groups)}
    def edit(m):
        t=m[0]
        def field(k):return re.search(r'\('+k+r' ([^)]+)\)',t)[1].strip('"')
        def xy(k):return tuple(map(float,field(k).split()))
        row=key((field('net'),field('layer'),float(field('width')),xy('start'),xy('end')))
        if row not in old:return t
        old.remove(row)
        return ''
    text=re.sub(r'\n\t\(segment\b[\s\S]*?\n\t\)',edit,text)
    assert not old,old
    start=text.index('\n\t(segment')
    text=text[:start]+''.join(render(q)for q in segments(1,groups))+text[start:]
    relief='(xy 197.417893 54.582107) (xy 198.832107 53.167893)'
    turn='(xy 197.125 54.289214) (xy 197.125 59.76) (xy 199.125 59.76) (xy 199.125 53.460786)'
    if area is not None:relief,turn=area
    assert text.count(relief)==1
    text=text.replace(relief,turn)
    path.write_text(text,encoding='utf-8')
