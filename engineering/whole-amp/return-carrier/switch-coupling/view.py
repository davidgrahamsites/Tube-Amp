"""Draw the two outer copper layers from the K study with the U2 port order."""
from pathlib import Path
from shapely.geometry import box
from model import section, board

def draw(path):
    pl = section(True)
    clip = box(*pl.crop)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="770" viewBox="0 0 1140 770" font-family="Arial,sans-serif">',
           '<title>Top view of the selected T05-K nets at U2</title><rect width="1140" height="770" fill="black"/>']
    def text(x, y, name, size=19, fill="#fff", anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{fill}" font-size="{size}">{name}</text>')
    def xy(x, y):
        return (43 + 34000 * (x - pl.crop[0]), 72 + 34000 * (pl.crop[3] - y))
    text(43, 41, "T05-K     /     U2 switch coupling", 25)
    text(1097, 40, "TOP VIEW     •     31 × 19 mm", 17, "#b5c5d8", "end")
    svg.append('<rect x="43" y="72" width="1054" height="646" stroke="#415065" fill="none"/>')
    colors = {"GND":"#38495d", "OUTPL":"#ff9643", "OUTNL":"#f4585e", "LINP":"#5ce6ff", "LINN":"#ab92ff"}
    for i in (8,1):
        layer = pl.copper_files()[i]
        for name, shape in pl.imported_nets(layer).items():
            signal = name.split("/")[-1]
            if signal not in colors or (i==8 and signal=="GND"):
                continue
            for poly in board.G.polygons_of(shape.intersection(clip)):
                rings = [poly.exterior, *poly.interiors]
                points = "".join("M"+" ".join("%.2f,%.2f"%xy(x,y) for x,y in ring.coords)+"Z" for ring in rings)
                opacity = 1 if i==1 else 0.46
                svg.append(f'<path d="{points}" fill-rule="evenodd" fill="{colors[signal]}" opacity="{opacity}"/>')
    for f in pl.drills():
        for h in f.drill.holes:
            if h.net not in colors or not pl.inside(h):
                continue
            x,y = xy(h.x,h.y)
            svg.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{h.d*17000:.2f}" fill="black" stroke="{colors[h.net]}"/>')
    for x,y,tx,ty,label,net in [
        (156.8,97.975,706,289,"1    OUTPL   ·   pin 23","OUTPL"),
        (156.8,99.275,706,517,"2    OUTNL   ·   pin 21","OUTNL"),
        (151.2,97.975,329,129,"3    LINP   ·   pin 10","LINP"),
        (151.2,98.625,285,554,"4    LINN   ·   pin 11","LINN")]:
        a,b=xy(x/1000,-y/1000)
        c=colors[net]
        start = tx if x>154 else tx+74
        svg.append(f'<path d="M{a:.2f} {b:.2f} L{start} {ty}" fill="none" stroke="white" stroke-width="1.6"/>')
        svg.append(f'<circle cx="{a:.2f}" cy="{b:.2f}" r="5.5" stroke="#000" fill="white"/>')
        svg.append(f'<rect x="{tx-96}" y="{ty-19}" width="192" height="36" fill="black" stroke="{c}"/>')
        text(tx,ty+6,label,18,c,"middle")
    text(519,355,"U2",19,"white","middle")
    text(519,379,"GND",16,"white","middle")
    text(980,207,"L1",22,"black","middle")
    text(980,605,"L2",22,"black","middle")
    text(43,751,"Bright traces on top    /    Dim traces on bottom    /    Gray ground pads    /    White dots at ports",18,"#c5d0dd")
    svg.append("</svg>")
    path.write_text("\n".join(svg))

if __name__ == "__main__":
    draw(Path(__file__).parent / "evidence" / "ports.svg")
