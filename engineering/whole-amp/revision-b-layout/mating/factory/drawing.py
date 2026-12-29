"""Make a top-view service drawing from the native survey. Positive Y points down."""
from html import escape


def num(n):
    return f"{n:.3f}".rstrip("0").rstrip(".")


def rect(box, attrs):
    x,y,r,b = box
    return (f'<rect x="{num(x)}" y="{num(y)}" width="{num(r-x)}" height="{num(b-y)}" '
            f'{attrs}/>')


def panel(y, caption, positions, trial):
    parts = []
    emit = parts.append
    emit(f'<g transform="translate(30 {y})">')
    emit(f'<text x="0" y="0" font-size="20" font-weight="bold">{caption}</text>')
    emit('<g transform="translate(0 18) scale(9) translate(-159 0)" clip-path="url(#limit)">')
    emit('<path d="M159 .25H273" fill="none" stroke-width=".25"/>')
    for x in range(160,240,10):
        emit(f'<path d="M{x} .25v1" fill="none" stroke-width=".12"/>')
        emit(f'<text x="{x+.25}" y="2.3" font-size="1.55">{x}</text>')
    hit = set(trial["left_full"]["overlaps"])
    for n, part in positions.items():
        a,b,c,d = part["box"]
        if a>274 or c<159 or b>45: continue
        emit("<g><title>"+escape(n)+"</title>")
        fill = "url(#hit)" if n in hit else "#000"
        emit(rect(part["box"], f'fill="{fill}" stroke-width=".20"'))
        for pin,net,x,y,w,h,r,dx,dy,mask in part["pads"]:
            dims=(x-w/2,y-h/2,x+w/2,y+h/2)
            emit(rect(dims,f'fill="#000" stroke="#f9cc80" stroke-width=".13" rx="{r}"'))
            if n=="J1109" and pin:
                emit(f'<text x="{x}" y="{y+.65}" text-anchor="middle" font-size="2">{pin}</text>')
        if n == "J1109":
            emit('<text x="253.7" y="15.9" font-size="2.5" text-anchor="middle" font-weight="bold">J1109</text>')
            emit('<path d="M237.25 13.22V34.78" stroke="#ffbd5c" stroke-width=".57"/>')
            emit('<text x="253.7" y="33.5" font-size="1.7" text-anchor="middle">Header opens left</text>')
        elif n in ("D3","D4","D5","D6","J1106","J1107","R503","R40","U1","JP025"):
            cx,cy=(a+c)/2,(b+d)/2
            rot = -90 if d-b > c-a else 0
            if n in ("J1106","J1107"):
                cx+=2.55 if rot else 0
                cy+=0 if rot else 2.50
            emit(f'<text transform="translate({cx} {cy}) rotate({rot})" font-size="2" '
                 f'style="paint-order:stroke;stroke:#000;stroke-width:.55" text-anchor="middle" y=".72" font-weight="bold">{n}</text>')
        emit("</g>")
    emit(rect(trial["left_full"]["box"], 'fill="none" stroke="#5ed6ff" stroke-width=".4" stroke-dasharray="1.7 .82"'))
    emit(rect(trial["left_minimum"]["box"], 'fill="none" stroke="#79ccf2" stroke-width=".26" stroke-dasharray=".4 .4"'))
    if not hit:
        emit('<path d="M231 23H192l4 -1.5M192 23l4 1.5" stroke-width=".45" stroke="#5ed6ff" fill="none"/>')
        emit('<text x="204" y="20.2" font-size="2.6" text-anchor="middle">Withdraw to the left</text>')
        emit('<text x="204" y="28" font-size="2.5" text-anchor="middle">50.50 × 21.52 mm</text>')
    emit('</g></g>')
    return "".join(parts)


def svg(old, new, result):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 965" role="img" aria-labelledby="name desc">
<title id="name">J1109 left-side plug withdrawal</title>
<desc id="desc">The dashed path crosses parts on the B1 board. Seven moves clear the path on the trial. The short dotted box shows the minimum possible plug projection. Positions in mm from the top left board datum.</desc>
<defs>
  <clipPath id="limit"><rect x="159" y="0" width="115" height="45"/></clipPath>
  <pattern id="hit" patternUnits="userSpaceOnUse" width="1" height="1"><path d="M0 1L1 0" stroke="#ff8878" stroke-width=".15"/></pattern>
  <style>text{{font-family:Arial,sans-serif;stroke:none;fill:#f5f9ff}}</style>
</defs>
<rect width="1100" height="965" fill="#000"/>
<g stroke="#bbd7ec">
{panel(32, "B1  /  Hatched parts block withdrawal", old, result["B1"])}
{panel(505, "Trial  /  J1109 stays fixed", new, result["trial"])}
</g></svg>
'''

def neighboring(new, result):
    pieces = []
    emit = pieces.append
    emit('''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 625" role="img" aria-labelledby="title note">
<title id="title">Mated body check at J1106 and J1107</title>
<desc id="note">G5 with JP025 at the front and G2 with J1110 beside the bleeders. Dashed boxes show mating projections. Each solid box shows a board courtyard. The stepped board edge ends at Y 108 behind the bleeders.</desc>
<rect width="1080" height="625" fill="#000"/>
<style>text{font-family:Arial,sans-serif;fill:#f5f9ff;stroke:none}</style>
<defs><clipPath id="cut"><rect width="52" height="55"/></clipPath></defs>''')
    for off,x0,y0,label,names in (
        (28,141,6,"J1106 by the discharge pickup",("JP025","J1106","D511","C29","D6")),
        (568,116,57,"J1107 by the bleed resistors",("J1110","J1107","J1111","J1105","R501","R546","C26"))):
        emit(f'<g transform="translate({off} 35)"><text font-size="20" font-weight="bold">{label}</text>')
        emit('<g transform="translate(0 17) scale(9.6)" clip-path="url(#cut)">')
        emit(f'<g transform="translate({-x0} {-y0})" fill="none" stroke="#bbd7ec">')
        for name, item in new.items():
            a,b,c,d = item["box"]
            if c<x0 or a>x0+52 or d<y0 or b>y0+55: continue
            emit(rect(item["box"],'stroke-width=".13"'))
            if name in result["trial"]["G"]:
                box = result["trial"]["G"][name]["box"]
                emit(rect(box,'stroke="#76dfff" stroke-width=".32" stroke-dasharray="1.15 .45"'))
            if name in names:
                x,y=(a+c)/2,(b+d)/2
                if name=="C29": y-=6
                if name=="D511": y=56
                if name=="D6": x-=3.5
                if name=="C26": x+=10; y+=25
                r=-90 if d-b>c-a and name not in ("C29","C26") else 0
                emit(f'<text transform="translate({x} {y}) rotate({r})" font-size="1.9" '
                     f'text-anchor="middle" y=".7" font-weight="bold">{name}</text>')
        if x0==116:
            emit('<path d="M116 123H125V110L127 108H168" stroke-width=".45"/>')
            emit('<text font-size="1.85" x="146" y="111">Board edge at Y 108</text>')
        emit('</g></g>')
        note = "1.50 mm between plugs" if x0==141 else "1.40 mm between plugs"
        emit(f'<text font-size="18" x="0" y="575">{note}</text></g>')
    emit('</svg>')
    return "".join(pieces)

