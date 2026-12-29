"""Collect mainland listings only on request. No login, quote or cart."""
import json
from pathlib import Path
import sys
from time import sleep

ROOT=Path(__file__).resolve().parent
TARGET=ROOT/'evidence/offers.json'
ITEMS={
 '118465':'LT3092IST#PBF','701569':'LT3092ITS8#TRPBF','607819':'LT3092EST#TRPBF',
 '3072699':'SN74HCS08PWR','3077049':'SN74HCS32QPWRQ1','3072608':'SN74HCS14QPWRQ1',
 '44691':'TPS3808G33DBVR','90527':'TPS70933DBVR','21629':'AO3400A',
 '742256':'RT0603BRD071K1L','742288':'RT0603BRD0733KL','476220':'RT0603BRD0722KL',
 '123807':'RT0603BRD07100KL','96405':'RT0603BRD0710KL','373968':'PTFR0603B5K10N9',
 '112001':'RT0603BRD071KL','50686':'CC0805KRX7R9BB104','87043':'GCM31MR71H105KA55L',
 '3071835':'SN74HCS08QPWRQ1',
 '329978':'GCJ21BR71H104KA01L','18617995':'GCM21BR71H104MA37K',
 '2063':'CL21B104KBCNNNC','28983':'CL21B104KCFNNNE',
 '442084':'GRM2195C1H103FA01D','3365237':'0805CG103J500NT',
 '78227':'GRM32DR71E106KA12L','2044117':'TMK325AB7106MM-P','360046':'TMK325AB7106KMHPR',
 '190095':'EEUFR1H101','2806278':'PTFR0603B6K80N9',
 '6887286':'AT0603BRE07499RL',
 '82640':'2N7002P,215',
 '44439477':'LM4040AIM3-3.3/TR','4248705':'LM4040DEX3-3.3-T','98952':'ATL431BQDBZR',
 '80321':'EVQP0405M',
 '3206693':'EVPASKC1A',
 '45228337':'TLV1814PWR',
}

def collect():
    sys.path.insert(0,str(ROOT.parent/'transition-fix'))
    from market import fetch
    data=json.loads(TARGET.read_bytes())if TARGET.exists()else dict(rows=[],order=False,quote=False,
        Shanghai_delivery=False,payment_confirmed=False)
    for key,part in ITEMS.items():
        if any(r['model']==part for r in data['rows']):continue
        if data['rows']:sleep(1.5)
        try:
            r=fetch(key,part)
        except Exception as exc:
            print(part,'check failed',type(exc).__name__,flush=True)
            continue
        print(part,r['record']['productCode'],r['total'],r['display_CNY'],flush=True)
        data['rows'].append(r)
        TARGET.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n')

if __name__=='__main__':
    if sys.argv[1:]!=['--sample']:raise SystemExit('Specify --sample for public catalog access')
    collect()
