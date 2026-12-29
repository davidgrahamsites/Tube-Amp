"""Cross-check the LCD transcription against the generator log and the raw traces."""
import csv
import json
import math
from pathlib import Path
from statistics import mean, pstdev
import re
import sys

def whole_cycle_level(data):
    # Use only complete cycles between rising crossings. Keep the result in raw codes.
    armed = False
    marks = []
    for i, v in enumerate(data):
        if v < 110:
            armed = True
        if v >= 130 and armed:
            marks.append(i)
            armed = False
    if len(data) != 15000 or len(marks) < 2 or min(data) <= 0 or max(data) >= 255:
        raise ValueError('Check trace size, cycles and clipping')
    return pstdev(data[marks[0]:marks[-1]])

def compile_data(root):
    d = root/'readings'
    log = (root/'readings.log').read_text()
    lines = (root/'lcd.txt').read_text().splitlines()
    targets = [20,25,31.5,40,50,63,80,100,125,160,200,250,315,400,500,630,800,1000,1250,1600,2000,2500,3150,4000,5000,6300,8000,10000,12500,16000,20000]
    if len(lines) != len(targets):
        raise ValueError('Incomplete measurement table')
    rows = []
    details = []
    for i,(line,hz) in enumerate(zip(lines,targets),1):
        k = '%02d'%i
        g = json.loads((d/(k+'.json')).read_text())[0]
        if g != dict(channel=1,outputOn=True,frequencyHz=hz,waveform='SIN',loadOhms='High Z',unit='VPP',amplitude=0.2,offsetV=0):
            raise ValueError(f'Check Rigol settings at {hz} Hz')
        values = list(map(float,line.split()))
        if len(values) != 10 or values[0] != hz or f'Recorded {k} {float(hz)} Hz' not in log:
            raise ValueError(f'Check row {k}')
        levels, peaks, measured = [], [], []
        for j in range(3):
            name = f'{k}-{j+1}'
            vmin,vmax,f = values[3*j+1:3*j+4]
            if not (vmin < 0 < vmax and abs(f/hz-1) < .01):
                raise ValueError(f'Check LCD {name}')
            screen = d/(name+'.png')
            if screen.read_bytes()[:8] != b'\x89PNG\r\n\x1a\n': raise ValueError(name)
            t = re.search(r'^(\S+) '+name+r'\.png$', log, re.M)[1]
            scale = int(re.search(' '+name+r' (\d+) us/div,',log)[1])
            level = whole_cycle_level((d/(name+'.bin')).read_bytes())
            levels.append(level)
            peaks.append(int(vmax-vmin))
            measured.append(f)
            details.append([hz,j+1,t,f,int(vmin),int(vmax),int(vmax-vmin),scale,round(level,6),f'readings/{name}.png'])
        rows.append([hz,*measured,*peaks,mean(peaks),min(peaks),max(peaks),mean(levels)])
    ref = next(r for r in rows if r[0] == 1000)
    final = []
    for r in rows:
        db = 20*math.log10(r[7]/ref[7])
        trace_db = 20*math.log10(r[10]/ref[10])
        final.append([*r[:7],round(r[7],4),r[8],r[9],round(db,5),round(trace_db,5)])
    for filename,header,body in [
        ('sweep.csv','rigol_Hz,scope1_Hz,scope2_Hz,scope3_Hz,Vpp1_mV,Vpp2_mV,Vpp3_mV,mean_mVpp,min_mVpp,max_mVpp,mean_dB_re_1kHz,raw_RMS_dB_re_1kHz',final),
        ('captures.csv','rigol_Hz,read,utc,scope_Hz,min_mV,max_mV,mVpp,us_per_div,raw_AC_RMS_codes,screen',details)]:
        with (root/filename).open('w',newline='') as file:
            w = csv.writer(file)
            w.writerow(header.split(','))
            w.writerows(body)
    print(len(final),len(details),'frequency points and screens')
    for r in final:
        print('%g Hz   %.2f mVpp   %+.4f dB   raw %+.4f dB' % (r[0],r[7],r[10],r[11]))
    print('Max relative frequency difference',max(abs(r[3]/r[0]-1) for r in details))
    print('Span',20*math.log10(max(r[7] for r in rows)/min(r[7] for r in rows)))
if __name__=='__main__':
    compile_data(Path(sys.argv[1]))
