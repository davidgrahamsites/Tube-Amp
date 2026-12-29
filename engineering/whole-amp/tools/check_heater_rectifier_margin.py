"""Compare low-drop rectifiers and doubler capacitance on the original 5 V winding."""
import json
from concurrent.futures import ProcessPoolExecutor

from check_five_volt_heater_feed import AMP, check


def compare(job):
    mains,line,idx,bank,thermal,step = job
    # Only the 10 A point is guaranteed. The 5 A points and the cold offset
    # are sensitivity assumptions. Impose reverse leakage across both banks.
    profiles = {'25C':((.42,.46),.0008),'cold':((.52,.56),.0008),
                '125C_bound':((.31,.35),.25)}
    diode,leak = profiles[thermal]
    result = check((mains,line,idx,True,step),bank_F=bank/1e6,fast_rectifier=diode,leakage_A=leak)
    return dict(bank_nominal_uF=bank,diode_temperature=thermal,leak_per_bank_A=leak,**result)


if __name__ == '__main__':
    cases = [(m,line,i,bank,temp,2.e-5) for m,line,i in [(220,.9,2),(120,1.1,0)]
             for bank in (10000,22000,33000) for temp in ('25C','cold','125C_bound')]
    cases.append((220,.9,2,22000,'cold',5.e-6))
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(compare,cases))
    output = AMP/'simulation/heater-rectifier-margin.json'
    output.write_text(json.dumps(dict(checkpoint='CB-238',diode='STPS20L25CT',
        source='https://www.st.com/resource/en/datasheet/stps20l25c.pdf',rows=rows,hardware_verified=False),indent=1)+'\n')
