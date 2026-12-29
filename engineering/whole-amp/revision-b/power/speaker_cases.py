"""Select a rated line point without rounding 235.4 V. Hand the matched drive to the speaker fixture."""
from pathlib import Path
import sys
import json
import loaded_guard as driver
from models import LINES


def choose(label):
    line,=[n for n in LINES if str(n)==label]
    return line


def main(folder,labels):
    assert labels and choose("235.4")==235.4 and choose("220")==220
    for label in labels:
        line=choose(label)
        p=driver.E/f'combined-{driver.g.KEY}-{line}.json'
        ref=json.loads(p.read_text())
        assert ref['checks']['audio_and_winding_only']
        assert all(float(q['input_mVpk'])==ref['drive_mVpk'] for q in ref['runs'][-2:])
        print('speaker_cases.py | matched 8 ohm input',line,ref['drive_mVpk'],flush=True)
        driver.run(folder,line,[128,256])


if __name__=='__main__':main(Path(sys.argv[1]),sys.argv[2:])
