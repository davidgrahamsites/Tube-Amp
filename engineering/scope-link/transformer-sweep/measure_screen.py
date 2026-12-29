"""Offline sine fit for a 320 × 234 Siglent LCD image.

The caller must supply the observed horizontal scale in microseconds/division.
The graticule, vertical scales and observed period are checked here. A matching
frequency cannot prove the capture is fresh. Feed only fresh frames. Output is
a fundamental amplitude in volts. RMS excludes DC, drift and other frequencies.
"""
import json
import sys
import numpy as np
from PIL import Image

VPIX = 0.5 / 25.0
XS = np.arange(16, 259)
KEYS = ('vpp', 'rms', 'ch1_vpp', 'ch2_vpp', 'residual')


def blank(reason, columns=0):
    return dict(dict.fromkeys(KEYS), columns=int(columns), ok=False, reason=reason)


def check_axes(rgb, masks, *, glyph_override=None):
    gray = np.all(rgb == 111, axis=2)
    # Horizontal rows start at 14 + 25*j. Vertical columns start at 10 + 25*j.
    rows = gray[39:190:25, 20:259:5].sum(axis=1)
    cols = gray[19:190:5, 35:236:25].sum(axis=0)
    if (rows >= 28).sum() < 6 or (cols >= 20).sum() < 8:
        raise ValueError('25 pixel graticule missing or covered')
    # LCD glyphs for "500mV", 5 columns plus one blank per character.
    glyph = np.array([0x27,0x45,0x45,0x45,0x39,0,
                      0x3e,0x51,0x49,0x45,0x3e,0,
                      0x3e,0x51,0x49,0x45,0x3e,0,
                      0x7c,0x04,0x7c,0x04,0x78,0,
                      0x1f,0x20,0x40,0x20,0x1f])
    if glyph_override is not None: glyph=np.asarray(glyph_override)
    for i, left in enumerate((30,105)):
        bits = masks[i][217:224, left:left+len(glyph)]
        if not np.array_equal((1 << np.arange(7)) @ bits, glyph):
            raise ValueError('CH%d scale not confirmed at 500 mV/div' % (i+1))


def midpoint(mask, max_width):
    field = mask[14:214, 16:259].copy()
    # Remove the frequency counter. Restrict the crop to the actual overlay.
    field[192-14:, 175-16:] = False
    rows = np.arange(14, 214)[:, None]
    low = np.where(field, rows, 999).min(axis=0)
    high = np.where(field, rows, -999).max(axis=0)
    visible = (high >= low) & (high-low < max_width)
    if ((low <= 15) | (high >= 212)).sum() >= 3:
        raise ValueError('trace reaches display rail')
    # Do not fill in crossings where one trace hides the other.
    return (low+high)*0.5, visible


def solve(x, vals, omega, trend=False):
    theta = x*omega
    parts = [np.ones_like(x), np.sin(theta), np.cos(theta)]
    if trend:
        parts.append(x/240.0)
    basis = np.column_stack(parts)
    coef = np.linalg.lstsq(basis, vals, rcond=None)[0]
    return coef, vals - basis @ coef


def measure_screen(frame, frequency_hz, us_per_div):
    try:
        hz, usec = float(frequency_hz), float(us_per_div)
        period = 25e6 / hz / usec
        cycles = (XS[-1]-XS[0])/period
        if hz <= 0 or usec <= 0 or not 1.35 <= cycles <= 12:
            return blank('need 1.35 to 12 cycles in the visible graticule')
        with Image.open(frame) as im:
            if im.size != (320,234):
                return blank('need native 320 x 234 LCD image')
            rgb = np.asarray(im.convert('RGB'))
        r,g,b = rgb.transpose(2,0,1)
        masks = ((r>160)&(g>150)&(b<94), (r<94)&(g>149)&(b>155))
        check_axes(rgb, masks)
        omega = 2*np.pi/period
        traces = [midpoint(m, max(8,int(np.ceil(90*omega))+3)) for m in masks]
        valid = traces[0][1] & traces[1][1]
        n = int(valid.sum())
        if n < 125 or any(chunk.sum()<9 for chunk in np.array_split(valid,6)):
            return blank('insufficient simultaneous columns', n)
        x = XS[valid].astype(float) - 137.0
        # Signs match upward-positive scope deflection. Channel constants
        # absorb the two independently positioned display reference markers.
        vals = -np.column_stack([tr[0][valid] for tr in traces])
        coeff, error = solve(x,vals,omega,True)
        # A few needle transients or cursor pixels must not set the gain.
        med = np.median(error,axis=0)
        mad = np.median(abs(error-med),axis=0)
        inlier = (abs(error-med)<=np.maximum(3.5,6*mad)).all(axis=1)
        if inlier.sum() < max(120,0.90*n):
            return blank('too many spurious trace points', n)
        x, vals = x[inlier], vals[inlier]
        n = len(x)
        if np.ptp(x) < max(200,1.20*period):
            return blank('insufficient simultaneous time span',n)
        phase = np.mod(x/period,1)
        if (np.histogram(phase,np.linspace(0,1,13))[0]>=3).sum()<11:
            return blank('too many missing phase regions',n)
        c0,e0 = solve(x,vals,omega)
        c1,e1 = solve(x,vals,omega,True)
        trend = np.sum(e1**2) < 0.85*np.sum(e0**2)
        c,e = (c1,e1) if trend else (c0,e0)
        if trend and np.max(abs(c[3]))>22:
            return blank('excessive baseline drift',n)
        a = np.hypot(c[1],c[2])
        delta = np.linalg.norm(c[1:3,0]-c[1:3,1])
        err = np.sqrt(np.mean(e**2,axis=0))
        res = np.sqrt(np.mean((e[:,0]-e[:,1])**2))
        if delta<2 or np.min(a)<0.75 or np.any(a<0.95*err):
            return blank('weak or missing channel or difference signal',n)
        if np.any(err>np.maximum(1.6,0.09*a)) or res>max(1.8,0.09*delta):
            return blank('incoherent waveform or wrong frequency/timebase',n)
        # Reject clipped traces, including those hidden underneath an overlay.
        fit_y = -(c[0] + np.outer(np.sin(XS*omega-137*omega),c[1])
                  + np.outer(np.cos(XS*omega-137*omega),c[2]))
        if trend:
            fit_y -= np.outer((XS-137)/240,c[3])
        if np.min(fit_y)<15 or np.max(fit_y)>212:
            return blank('fitted waveform crosses display rail',n)
        # Estimate phase slip at the nominal frequency by also fitting the
        # derivative wrt frequency. The returned amplitudes never use a
        # free-frequency fit. Poorly correlated records were rejected above.
        theta = omega*x
        driver = int(np.argmax(a))
        slope = theta * (np.cos(theta)*c[1,driver]-np.sin(theta)*c[2,driver])
        ortho = solve(x,slope,omega,trend)[1]
        slip = abs(ortho @ e[:,driver]) / max(1e-12,ortho @ ortho)
        if slip > min(0.016,0.035/cycles):
            return blank('trace period differs from requested frequency/timebase',n)
        return dict(vpp=float(2*VPIX*delta), rms=float(VPIX*delta/np.sqrt(2)),
                    ch1_vpp=float(2*VPIX*a[0]), ch2_vpp=float(2*VPIX*a[1]),
                    residual=float(VPIX*res), columns=n, ok=True, reason='')
    except (ValueError,OSError,ZeroDivisionError,OverflowError,TypeError,
            np.linalg.LinAlgError) as exc:
        return blank(str(exc))


if __name__ == '__main__':
    result = (measure_screen(*sys.argv[1:]) if len(sys.argv)==4
              else blank('usage: measure_screen.py frame frequency_Hz us_per_div'))
    print(json.dumps(result,allow_nan=False))

