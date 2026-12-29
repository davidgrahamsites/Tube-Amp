"""Verify the saved warm circuit studies in a new directory. Do not update results."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import rebuild_warm as build

HERE=Path(__file__).resolve().parent
STUDIES=('action_review','filter_level','pin_balance','source_observer','joint_review',
         'long_window','line_review','contact_review','phase_lag','tail_review',
         'energy_review','pulse_limits','double_review','opening_state','double_steps')


def check(folder,models,studies=STUDIES):
    build.generate(folder,models)
    doc=build.verify(folder)
    assert json.dumps(doc,indent=1,allow_nan=False)+'\n'==build.OUT.read_text()
    print('warm_checks.py verified',doc['regenerated'],'circuits and',doc['negative_controls'],'rejections',flush=True)
    for name in studies:
        args=['--check',str(folder)] if name=='pulse_limits' else [str(folder),'--check']
        result=subprocess.run([sys.executable,'-B',str(HERE/(name+'.py')),*args],
                              cwd=HERE.parent,stdout=subprocess.PIPE,text=True,check=True)
        print(name,'passed',result.stdout.splitlines()[0][:86],flush=True)
    print('Verified',len(studies),'studies with rebuilt inputs',flush=True)


def main():
    if not __debug__:raise RuntimeError('Enable Python assertions')
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--models',type=Path,default=Path.home()/'.cache'/'renegade')
    cli.add_argument('--check',action='store_true',required=True)
    opts=cli.parse_args()
    with TemporaryDirectory() as work:
        check(Path(work),opts.models)


if __name__=='__main__':main()
