"""Test a two-diode shunt on C27 with the original rectifier and bias divider."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

from check_mixer_limiter import amp,run,network,DIVIDERS,BAV199_SHA,vendor_model


def shunt(net,count,volts,slopes=(300,80)):
    # Per-diode straight lines through the 50 uA test point. The two slopes
    # are sensitivity assumptions based on differential resistance at 1/5 mA.
    if count:
        start=count*(volts-.00005*slopes[0])
        bend=count*(volts+.00095*slopes[0])
        low,high=slopes[0]*count,slopes[1]*count
        sense=(f'1000*(max(0,V(0,bias_filter)-{start})/{low}'
               f'+max(0,V(0,bias_filter)-{bend})*{1/high-1/low})')
    else:
        sense='0'
    assert 'C27 bias_filter 0 10u' in net
    return net.replace('.end\n',f'Bcurrent z_ma 0 V={sense}\nGz 0 bias_filter z_ma 0 .001\n.end\n')


def test(job, *, slopes=(300,80)):
    args,bav,kind,count,volts=job
    model=vendor_model(Path(bav),BAV199_SHA,'DI_BAV199')
    def insert(deck):
        return shunt(network(deck,model,*DIVIDERS[kind]),count,volts,slopes)
    try:
        row=run(args,add_network=insert,extra_nodes=('bias_filter','z_ma'),duration=2.4)
    except (AssertionError,ValueError) as err:
        return dict(case=args[2],diodes=count,V50_V=volts,unresolved=str(err)[-700:])
    return {**row,'diodes':count,'V50_V':volts}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav'):
        parser.add_argument(name)
    parser.add_argument('--divider',choices=DIVIDERS,required=True)
    args=parser.parse_args()
    config=[('low_25W',.9,8.26,2,27),('nom_idle',1,0,2,27),
            ('high_200mV',1.1,200,2,27),('high_1V',1.1,1000,2,27)]
    config += [('high_idle',1.1,0,count,volt) for count,volt in
               ((2,26.5),(2,27),(2,27.5),(2,27.5+.0253*60),(1,27),(0,27))]
    with TemporaryDirectory() as temp:
        xml=str(Path(temp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs=[(((args.sic,args.diode),xml,name,line,drive,0,144),
               args.bav,args.divider,count,v) for name,line,drive,count,v in config]
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(test,jobs))
    (amp.AMP/'simulation/bias-shunt.json').write_text(json.dumps(dict(checkpoint='CB-225',
          limiter=args.divider,part='Nexperia BZX58550-B27',rows=rows,hardware_validated=False),indent=1)+'\n')
