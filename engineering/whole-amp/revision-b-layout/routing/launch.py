"""Bring fine-pitch lands to usable track starts. Coordinates are relative to the device."""
from centers import rot

# (pin numbers, track width, ordered centerline vertices). Keep every lane on the front.
# Pins 8/9 and 23/24 share copper. The RTN heel under pin 15 bonds to pin 25.
RHF=[
    ((8,9),.60,[(-.80,2.43),(-.80,3.53)]),
    ((10,),.30,[(0,2.96),(0,3.75)]),
    ((12,),.30,[(1.05,2.48),(1.05,3.45)]),
    ((14,),.30,[(2.53,1.08),(3.21,1.76),(3.52,1.76)]),
    ((15,25),.30,[(2.53,.42),(3.60,.42)]),
    ((17,),.30,[(2.5,-.50),(3.63,-.50)]),
    ((19,),.30,[(1.98,-1.58),(3.58,-1.58)]),
    ((20,),.30,[(1.08,-2.48),(1.08,-3.6)]),
    ((23,24),.60,[(-.80,-2.43),(-.80,-3.60)])]
DSE=[]
for s,nums in ((-1,[1,2,3]),(1,[6,5,4])):
    for y,num in zip((-1,0,1),nums):
        path=[(.81*s,.59*y),(1.42*s,1.2*y),(2.18*s,1.2*y)] if y else [(1.22*s,0),(2.22*s,0)]
        DSE.append(((num,),.30,path))


def add(parts,centers,tracks):
    contacts={}
    for ref,lanes in (('U210',RHF),('U3',DSE)):
        pinout=parts[ref]['part']['pins']
        x,y,angle=centers[ref]
        assert parts[ref]['pivot']==(0.,0.)
        for numbers,width,points in lanes:
            names={pinout[str(n)] for n in numbers}
            assert len(names)==1 and '' not in names
            name=names.pop()
            coords=[]
            for u,v in points:
                a,b=rot(u,v,angle)
                coords.append((round(x+a,5),round(y+b,5)))
            for p,q in zip(coords,coords[1:]):
                tracks.append([name,0,*p,*q,width])
            for n in numbers:
                contacts[ref+'.'+str(n)]=(name,coords[-1])
        assert all(ref+'.'+n in contacts for n,net in pinout.items() if net)
    return contacts
