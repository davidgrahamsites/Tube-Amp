"""Draw the direct recording and matched-load results for the instrument survey."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

SIM = Path(__file__).resolve().parents[1] / 'simulation'
plt.rcParams.update({'font.size': 11, 'svg.fonttype': 'none', 'svg.hashsalt': 'renegade-instrument-survey'})
direct = json.loads((SIM / 'instrument-di-survey.json').read_bytes())
power = json.loads((SIM / 'instrument-power-transfer.json').read_bytes())
rows = {r['group']: r for r in direct['group_summary']}
samples = [('Fender Strat Clean Neck SC','Strat neck, single coil'),
           ('Ibanez Power Strat Clean Bridge HU','Ibanez bridge, humbucker'),
           ('Ibanez Power Strat Clean Neck HU','Ibanez neck, humbucker'),
           ('Crafter GAE-8/N acoustic pickup','Crafter, acoustic pickup')]
fig, (upper, lower) = plt.subplots(2, 1, figsize=(9.3, 8.0), layout='constrained')
fig.set_facecolor('#ffffff')
y = np.arange(len(samples))
for key,shift,color,label in [('early',-.13,'#12677A','Early window'),('late',.13,'#B45023','Later window')]:
    values = [rows[name][key]['median_fraction_dB'][3] for name, _ in samples]
    upper.scatter(values,y+shift,label=label,color=color,s=55,zorder=3)
    for v, yy in zip(values,y+shift):
        upper.annotate(f'{v:.1f}',(v,yy),xytext=(7,0),textcoords='offset points',va='center',fontsize=9)
upper.set_yticks(y,[label for _,label in samples])
upper.set_ylim(3.55,-0.55)
upper.set_xlim(-65,-20)
upper.set_title('How much of the recorded guitar signal falls between 5 and 10 kHz?',loc='left',weight='bold')
upper.set_xlabel('Median energy in the band, dB relative to total 20 Hz–20 kHz energy')
upper.grid(axis='x',alpha=.2)
upper.legend(loc='lower left',fontsize=9)
for tap, color, style in zip(power['dense_power_transfer']['taps'],['#12677A','#B45023','#605297'],['-','--',':']):
    data = np.asarray(tap['points'])
    lower.semilogx(data[:,0],data[:,2],style,color=color,label=f"{tap['tap_ohm']} Ω load",linewidth=2.1)
lower.axhline(0,color='#35464b',linewidth=.65)
for f, note, height in [(30.87,'Bass B',-3.5),(82.41,'Guitar E',-3.5),(343,'343 Hz',-1.7),(6106,'6.1 kHz',3.0)]:
    lower.axvline(f,color='#68787c',linewidth=.6,alpha=.55)
    lower.annotate(note,(f,height),xytext=(3,0),textcoords='offset points',fontsize=9)
lower.set_ylim(-5.5,7.5)
lower.set_xlim(27.5,20000)
lower.set_title('Speaker power at the same measured guitar-jack voltage',loc='left',weight='bold')
lower.set_xlabel('Frequency, Hz')
lower.set_ylabel('dB relative to 1 kHz on each tap')
lower.grid(which='both',axis='both',alpha=.16)
lower.legend(loc='lower right',fontsize=9)
fig.savefig(SIM / 'instrument-pickup-power.svg',metadata={'Date':None})
