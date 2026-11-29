"""Calculate R922 operating stress and its continuous fault envelope at each named ambient."""
import json
import math
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1]


def cases(watts, voltage, ppm):
    rows=[]
    for ambient in (70,85,100,125):
        delta=ambient-25
        # Opposed initial tolerance and independent temperature drift. TCR is per kelvin.
        lower=470000*.99*(1-ppm*1e-6*delta)
        upper=470000*1.01*(1+ppm*1e-6*delta)
        partner_min=470000*.99*(1-100e-6*delta)
        rated=watts*min(1,(155-ambient)/(155-70))
        limit=min(voltage,math.sqrt(rated*lower))
        for rail in (300,320,350):
            dc_high=rail*upper/(upper+partner_min)
            v = dc_high+6.5  # conservative audio swing at PA input; 135 V peak / gain 25 = 5.4 V.
            rows.append(dict(ambient_C=ambient,rail_V=rail,divider_DC_max_V=dc_high,
                             normal_with_audio_V=v,normal_W_upper_bound=v*v/lower,
                             allowed_W=rated,continuous_limit_V=limit,
                             lower_arm_short_W=rail*rail/lower,
                             continuous_lower_arm_short_within_rating=rail<=limit))
    return rows


def calculate():
    rows=cases(2,500,100)
    smaller=cases(.6,350,50)
    assert all(r['normal_with_audio_V']<r['continuous_limit_V'] for r in rows)
    assert all(r['continuous_lower_arm_short_within_rating'] for r in rows)
    assert not next(r for r in smaller if r['ambient_C']==125 and r['rail_V']==320)['continuous_lower_arm_short_within_rating']
    return dict(checkpoint='CB-158',part='FMP200FTF52-470K',rating_source='https://yageogroup.com/content/datasheet/asset/file/YAGEO-FMP_DATASHEET',
                rejected_MF0207_rows=smaller,
                assumptions='Steady divider, separate 6.5 V peak input swing allowance, independent resistor tolerance and temperature drift. Lower-arm short applies the full rail indefinitely. Neither a rail-collapse waveform nor an amplifier fault-survival test.',
                rows=rows)


if __name__=='__main__':
    (MODULE/'review/pa-bias-rating.json').write_text(json.dumps(calculate(),indent=2)+'\n')
