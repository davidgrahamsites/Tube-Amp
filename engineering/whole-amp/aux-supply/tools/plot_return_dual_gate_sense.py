"""Plot which local bias-protection path still removes permission after one fault."""
import json
from pathlib import Path
import matplotlib.pyplot as plt

root=Path(__file__).resolve().parents[1]/'results'
j=json.loads((root/'return-dual-gate-sense.json').read_text())
labels=['Direct READY','Clock · no extra edge','Clock · one extra edge','Clock · two extra edges','Clock · three extra edges']
values=[j['worst_ready_us'],*j['clock_veto_maxima_us']]
fig,ax=plt.subplots(figsize=(8.1,3.5),layout='constrained')
ax.barh(range(5),values,color=['#16665d','#44697b','#44697b','#44697b','#a44835'])
ax.axvline(100,ls='--',lw=1.4,color='#342f31')
for y,t in enumerate(values):ax.text(t+1,y,f'{t:.1f}',va='center',fontsize=10)
ax.text(100.8,.25,'100 µs limit',fontsize=9,color='#342f31')
ax.set(yticks=range(5),yticklabels=labels,xlabel='Microseconds after falling gate voltage crosses the common boundary',
       title='Estimated latest permission removal through the surviving path',xlim=(0,max(values)+10),ylim=(4.6,-.6))
ax.grid(axis='x',alpha=.15)
plt.rcParams['svg.hashsalt']='cb486-gate-veto'
fig.savefig(root/'return-dual-gate-sense.svg',metadata={'Date':None})
