"""Reduce the signed warm amplifier to signal stages with fixed supply voltages."""
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent
REFERENCE=HERE.parent/'evidence/combined-offCguard-198.json'
RECORD=json.loads(REFERENCE.read_bytes())['runs'][-1]
RATED=RECORD['input_mVpk']
STRESS=RECORD['steady_winding_sensor']['stress'][-1]
BANK=RECORD['last_four_100ms'][-1]['bank_and_pass']
GAIN=STRESS['fx_return']['rms']/STRESS['external_send']['rms']
RAILS={n:BANK[n]['mean'] for n in ['b_main','b_pre','b_early']}
RAILS.update(bias_grid=STRESS['bias_grid']['mean'],screen_limited=BANK['b_screen']['mean']-6)
def reduced(d,channel='clean'):
    assert channel in ('clean','drive')
    amp=d[:d.index('C601 FX_RETURN')]+d[d.index('R612 FX_RETURN'):d.index('Xloop_U901_0')]+d[d.index('Rk2_0 '):d.index('Vpos pos15')]+d[d.index('CblockA CL_P1'):d.index('* cutoff study')]
    if channel=='drive':
        amp=amp.replace('RK1A INPUT_STOP CL_IN .05','RK1A INPUT_STOP DR_IN .05').replace('RK1B DR_G2 0 .05','RK1B CL_G2 0 .05')
        for i in range(4):
            line,=[x for x in amp.splitlines() if x.startswith('Rk2_'+str(i)+' ')]
            assert line.split()[-1]==('.05' if i%2==0 else '1T')
            amp=amp.replace(line,line.rsplit(' ',1)[0]+(' 1T' if i%2==0 else ' .05'))
    amp+='\n'.join(f'V{name} {name} 0 {v}' for name,v in RAILS.items())+'\n'
    return amp+f'''Efx FX_RETURN 0 jack_tip 0 {GAIN}
Vwet OUT_BUF 0 0
Vdrive_env envelope 0 PWL(0 0 .004 1)
Rref loop_n88 0 1T
Rlow low 0 1
.end
'''
