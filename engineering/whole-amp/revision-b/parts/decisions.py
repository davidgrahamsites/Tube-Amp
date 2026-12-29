"""Read the reviewed position changes. Do not infer that a drawing name is an approved part."""
from pathlib import Path
import json

BASE=Path(__file__).resolve().parent
R=BASE.parent
M=R.parents[1]/'component-selection'/'current-build'


def load(name='positions'):
    data=json.loads((BASE/(name+'.json')).read_text())
    assert data['hardware_verified'] is False and data['approved_quantity']==0
    return data['decisions']


def path_to_source(raw):
    if raw.startswith('https://'):return raw
    file,_,anchor=raw.partition('#')
    file=(R/file[2:]) if file.startswith('B/') else (M/file)
    if not file.is_file():raise FileNotFoundError(file)
    if anchor and 'id="'+anchor+'"' not in file.read_text():raise ValueError((file,anchor))
    return file


def changes():
    index={}
    for record in load():
        assert record['board'] in ('Main','PowerControl','Reverb')
        assert record['ratings'] and record['check']
        path_to_source(record['source'])
        for ref in record['refs']:
            code=(record['board'],ref)
            if code in index:raise ValueError(code)
            index[code]={k:v for k,v in record.items() if k not in ('refs','board')}
    return index
