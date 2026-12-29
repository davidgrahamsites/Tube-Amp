"""Recreate the input cards in memory from a private model folder. Never solve a waveform."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile

HERE=Path(__file__).resolve().parent


def read_only(event,args):
    if event in ('subprocess.Popen','os.system','os.rename','os.remove','os.rmdir','os.mkdir','socket.connect'):
        raise RuntimeError(event)
    if event=='open' and args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC):
        raise PermissionError(event,args[0])


def reject_solve(*args,**kwargs):
    raise RuntimeError('This replay reads the saved model without a waveform solve.')


def verify(folder):
    if not __debug__ or not sys.dont_write_bytecode:
        raise RuntimeError('Use Python -B with assertions enabled.')
    # Set the existing path first. The default temporary path lookup probes it with a file.
    tempfile.tempdir=os.environ.get('TMPDIR','/tmp')
    sys.addaudithook(read_only)
    sys.path.insert(0,str(HERE.parent/'heat'))
    import profiles
    profiles.w.simulate=reject_solve
    data=json.loads((HERE/'evidence/current.json').read_text())
    for name,digest in data['sources'].items():
        source=HERE.parent.parent/name
        assert sha256(source.read_bytes()).hexdigest()==digest,name
    for key in data['power_paths']:
        path=HERE.parent/'evidence'/f'loss-{key}.json'
        d=json.loads(path.read_text())
        args=folder,d['line_V'],d['steps']
        if 'profile' in d:
            _,replay=profiles.make(*args,d['profile'])
        else:
            _,replay=profiles.w.circuit(*args)
        for field,value in replay.items():
            assert d[field]==value,(key,field)
    print('Verified sources',len(data['sources']),'input receipts',len(data['power_paths']))


if __name__=='__main__':
    verify(Path(sys.argv[1]))
