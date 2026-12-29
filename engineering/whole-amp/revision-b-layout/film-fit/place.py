"""Power board trial. All coordinates in mm. Positive board y points toward the rear."""
from math import cos, sin, radians
from os import environ

LIMITED = environ.get("RENEGADE_FILM_VARIANT","revised") == "limited"
FRONT, REAR = (13.50,50.08) if LIMITED else (13.40,49.92)
RIGHT, LOW, CT = (77.84,93.76,146.90) if LIMITED else (77.65,93.78,147.10)
HEAT = 19.40 if LIMITED else 21.15
HALF = 5.45 if LIMITED else 4.50

FILMS = {
    "C12": (55.46, FRONT), "C13": (55.46, REAR),
    "C25": (123.995, FRONT), "C26": (123.995, REAR),
}
HEADER = 78.20
MID = 94.45
STEP = 7.35
LADDER = [round(MID + i * STEP, 4) for i in range(1,4)]
BLEED = [91.15, 100.5]
PAIR = 12.31
A = 7.95
B = 68.55


def r(x):
    return round(x, 6)


def turn(point, angle):
    a, b = point
    return r(a*cos(radians(angle))+b*sin(radians(angle))), r(-a*sin(radians(angle))+b*cos(radians(angle)))


def where(at, point):
    a, b = turn(point, at[2])
    return r(at[0]+a), r(at[1]+b)


def placements():
    seats = {
        "R550":(14.65,61.14,90), "R551":(14.65,43.31,90), "R552":(14.65,25.85,90),
        "J1108":(HEAT,HEADER,180), "J1105":(39.9,HEADER,180),
        "JP024":(90.8,HEADER,180),"J1111":(118.2,HEADER,180),"JP025":(170.5,RIGHT,180),"J1106":(167.78,16.65,-90),"D6":(179.3,39.6,0),
        "J1110":(130.5,LOW,-90),"J1107":(CT,LOW,-90),
    }
    for ref,(x,y) in FILMS.items():
        angle = 180 if ref == "C26" else 0
        seats[ref] = (*where((x,y,angle),(-26.25,-5.10)),angle)
    for x0,ids in [(A,[508,510,514,512]), (B,[509,511,515,513])]:
        for i,num in enumerate(ids):
            seats["R"+str(num)] = (r(x0+i*PAIR+(10.16 if i>1 else 0)),MID,180 if i>1 else 0)
    for row,y in enumerate(LADDER):
        for i in range(4):
            seats[f"R{523+4*row-i}"] = (r(A+i*PAIR+10.16),y,180)
            seats[f"R{532+4*row+i}"] = (r(B+i*PAIR),y,0)
    for y,ids in zip(BLEED,[[501,544,545,502],[546,547,548,549]]):
        for i,num in enumerate(ids):
            seats[f"R{num}"] = (r([157.88,175.5,193.12,210.74][i]),y,0)
    return seats


def gaps():
    """Centerline end points of 1.30 mm routed slots. Each open cut has two semicircular ends."""
    slots=[]
    for a,b in zip([MID,*LADDER],LADDER):
        y=r((a+b)/2)
        for x0 in (A,B):
            for i in (1,3):
                x=r(x0+i*PAIR-(PAIR-10.16)/2)
                slots.append((r(x-HALF),r(x+HALF),y))
        if a==MID:
            for x in (r(A+3*PAIR+10.16),B):
                slots.append((r(x-3.85),r(x+3.85),y))
    for i in range(1,4):
        x=157.88+17.62*i-1.19
        slots.append((r(x-6.4),r(x+6.4),r(sum(BLEED)/2)))
    return sorted(slots,key=lambda item:(item[2],item[0]))

