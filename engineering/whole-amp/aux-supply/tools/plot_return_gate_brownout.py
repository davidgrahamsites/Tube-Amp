"""Draw the measured quantities to capture from the CB-484 circuit and arithmetic."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

results=Path(__file__).resolve().parents[1]/'results'
data=json.loads((results/'return-gate-brownout.json').read_text())
old=data['original'];new=data['candidate']
c=2.2e-6;r=33000.;load=.003; tau=c*r
us=np.linspace(0,2700,600)
gate=(old['falling_rail_threshold_V']+r*load)*np.exp(-us*1e-6/tau)-r*load
fig,(left,right)=plt.subplots(1,2,figsize=(10,3.9),layout='constrained')
line,=left.plot(us/1000,gate,color='#773d27',lw=2)
left.axhline(15.75,color='#566369',ls='--',lw=1)
left.plot(old['from_trip_to_floor_us']/1000,15.75,'o',color='#773d27')
left.text(.24,15.8,'15.75 V audio test floor',fontsize=9)
x_end=old['from_trip_to_last_guaranteed_shunt_current_us']/1000
left.plot(x_end,old['lowest_gate_with_shunt_regulated_in_budget_V'],'o',color='#15695f')
left.text(.23,12.14,'Clock supply still regulated here',fontsize=9,color='#17584e')
left.annotate('',xy=(x_end,12.06),xytext=(1.96,12.12),arrowprops=dict(arrowstyle='->',color='#17584e'))
left.set(title='Original monitor at its latest trip point',xlabel='Milliseconds after the 15.988 V crossing',ylabel='Gate-supply voltage (V)',xlim=(0,2.7),ylim=(11.5,16.35))
left.grid(alpha=.2)
widths=[max(i['estimated_to_permission_us'] for i in data['timing']),max(i['estimated_open_to_permission_us'] for i in data['output_open'])]
right.barh([1,0],widths,color=['#16665d','#3e657a'],height=.48)
right.axvline(100,color='#773d27',linestyle='--');right.text(99,.53,'100 µs limit',ha='right',fontsize=9)
for y,w in zip((1,0),widths):right.text(w+2,y,f'{w:.2f} µs',va='center',fontsize=10)
right.set(title='Proposed monitor and central permission',xlabel='Estimated time to remove permission (µs)',yticks=[1,0],yticklabels=['Bias falls','Output opens'],xlim=(0,108),ylim=(-.52,1.53))
right.grid(axis='x',alpha=.2)
plt.rcParams['svg.hashsalt']='cb484-gate-brownout'
fig.savefig(results/'return-gate-brownout.svg',metadata={'Date':None})
plt.close(fig)
