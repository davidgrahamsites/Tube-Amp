"""Check the 16 or 20 kHz band in the same three 96 kHz EG-IPT recordings."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import struct
from urllib.request import Request, urlopen
import wave
import zlib

import numpy as np

URL = "https://zenodo.org/records/15205644/files/EG-IPT.zip"
ARCHIVE_SIZE = 23757983313
PREFIX = "EG-IPT/HB-bridge/{}/ordinario/HB-bridge_ordinario_18-{}_1s_{}.wav"
MEMBERS = [
    (PREFIX.format("DI","10","DI"), 9200540805, 1629368, "5042dd1717728aa3bf34cd779b03743525d845716f9949bb5102bac11e8c8690"),
    (PREFIX.format("DI","04","DI"), 9202863060, 1498067, "a8d8c4f8a22f17bcb22d9fc206e92b9f6dc4734921abc757322bbb33911f6920"),
    (PREFIX.format("cond","10","cond"), 13167718321, 1643929, "c0f55eff0aa2e8448e1a789c61d14ffa4e9e36dea95007913620b6dba3b41f59"),
]
FS = 96000
N = 8192
BIN = FS/N
STARTS = (0.015, 0.015+N/FS)


def byte_range(start, size):
    if size > 2_000_000:
        raise ValueError("A member request exceeds the bounded download size.")
    req = Request(f"{URL}?download=1&r={start}", headers={"Range":f"bytes={start}-{start+size-1}", "Accept-Encoding":"identity"})
    with urlopen(req, timeout=20) as response:
        assert response.status==206 and response.headers["Content-Range"]==f"bytes {start}-{start+size-1}/{ARCHIVE_SIZE}"
        data = response.read(size+1)
        assert len(data)==size
        return data


def get_member(member, cache):
    name, offset, size, digest = member
    path = cache / Path(name).name
    if path.is_file() and sha256(path.read_bytes()).hexdigest()==digest:
        return path.read_bytes()
    head = struct.unpack("<4s5H3I2H", byte_range(offset,30))
    assert head[0]==b"PK\x03\x04" and head[3]==8
    fields = byte_range(offset+30,sum(head[-2:]))
    assert fields[:head[-2]].decode()==name
    raw = zlib.decompress(byte_range(offset+30+len(fields),size),-15)
    assert sha256(raw).hexdigest()==digest
    cache.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return raw


def spectrum(samples):
    weight = np.hanning(N)
    return 2*abs(np.fft.rfft(samples*weight))/sum(weight)


def db(x):
    return 20*np.log10(np.maximum(abs(x),1e-15))


def peak(s, index):
    a,b,c = np.log(np.maximum(s[index-1:index+2],1e-18))
    offset = .5*(a-c)/(a-2*b+c)
    return (index+offset)*BIN, np.exp(b-.25*(a-c)*offset)


def local_floor(s, i):
    return np.median(np.r_[s[i-15:i-3],s[i+4:i+16]])


def train(s):
    maxima = np.flatnonzero((s[1:-1]>s[2:])&(s[1:-1]>s[:-2]))+1
    i = max((i for i in maxima if 300<i*BIN<470),key=lambda i:s[i])
    f0,_ = peak(s,i)
    # Fit lower partials only. Cubic stretch approximates string inharmonicity
    # locally. A held-out upper partial must land near the extrapolated series.
    fit = np.array([f0,0.0])
    partials = [(1,f0)]
    for n in range(2,40):
        expect = np.dot([n,n**3],fit)
        if expect > 13500:
            break
        nearby = [i for i in maxima if abs(i*BIN-expect)<2*BIN]
        if not nearby:
            continue
        strongest = max(nearby,key=lambda i:s[i])
        if db(s[strongest]/local_floor(s,strongest)) < 15:
            continue
        freq,_ = peak(s,strongest)
        partials.append((n,freq))
        if len(partials)>=5:
            order, observed = np.array(partials).T
            matrix = np.column_stack([order,order**3])
            fit = np.linalg.lstsq(matrix,observed,rcond=None)[0]
    order, observed = np.array(partials).T
    residual = observed-np.column_stack([order,order**3])@fit
    return fit, len(order), float(np.sqrt(np.mean(residual**2)))


def analyze(member, raw, reference=None, band_Hz=(15000,17000)):
    low, high = band_Hz
    with wave.open(io.BytesIO(raw)) as wav:
        assert (wav.getframerate(),wav.getnchannels(),wav.getsampwidth())==(FS,1,3)
        bits = np.frombuffer(wav.readframes(wav.getnframes()),dtype=np.uint8).reshape(-1,3).astype(np.int32)
    unsigned = bits[:,0]+(bits[:,1]<<8)+(bits[:,2]<<16)
    audio = ((unsigned^0x800000)-0x800000)/2**23
    late = spectrum(audio[-2*N:-N])
    results = []
    for j,start in enumerate(STARTS):
        first = round(start*FS)
        s = spectrum(audio[first:first+N])
        if reference is None:
            fit, count, rms = train(s)
        else:
            fit, count, rms = reference["frames"][j]["lower_frequency_fit"], None, None
        upper = []
        for n in range(20,80):
            expect = np.dot([n,n**3],fit)
            if not low<=expect<=high:
                continue
            center = round(expect/BIN)
            i = center-1+np.argmax(s[center-1:center+2])
            if s[i]<s[i-1] or s[i]<s[i+1]:
                continue
            f,amp = peak(s,i)
            main_peak = np.argmax(s[1:round(5000/BIN)])+1
            _,main_amp = peak(s,main_peak)
            line = dict(order=n, predicted_Hz=expect, observed_Hz=f, error_Hz=f-expect,
                        below_strongest_partial_dB=db(main_amp/amp), above_local_median_dB=db(amp/local_floor(s,i)),
                        above_same_frequency_late_dB=db(amp/max(late[i-1:i+2])))
            line["detected"] = bool(abs(f-expect)<=1.5*BIN and line["above_local_median_dB"]>=10
                                    and line["above_same_frequency_late_dB"]>=6)
            upper.append(line)
        frequencies = np.arange(len(s))*BIN
        band = s[(frequencies>=low)&(frequencies<=high)]
        results.append(dict(start_s=start, lower_frequency_fit=list(fit), training_peaks=count,
                            training_rms_Hz=rms, lines=upper, band_energy_relative_to_total_dB=float(
                                10*np.log10(np.sum(band**2)/np.sum(s**2)))))
    repeated = sorted(set.intersection(*[{l["order"] for l in f["lines"] if l["detected"]} for f in results]))
    return dict(member=member[0], sha256=member[-1], reference_fit="matched DI" if reference else "this DI",
                late_window_start_s=(len(audio)-2*N)/FS, frames=results, detected_in_both_windows=repeated)


def main(cache, center_kHz=16):
    low, high = center_kHz-1, center_kHz+1
    rows=[]
    for i,m in enumerate(MEMBERS):
        rows.append(analyze(m,get_member(m,cache),rows[0] if i==2 else None,(low*1000, high*1000)))
    result = dict(source="https://doi.org/10.5281/zenodo.15205644", attribution="Marco Fiorini, Nicolas Brochec, Joakim Borg and Riccardo Pasini, EG-IPT Dataset, version 1 (2025), CC BY 4.0",
                  acquisition="Two ordinary first-string notes, selected by directory order before spectral analysis; matching AKG C414 cabinet recording for the first note.",
                  sample_rate_Hz=FS, FFT_length=N, window="Hann", bin_Hz=BIN,
                  band_Hz=[low*1000,high*1000],
                  method=f"Fit f(n)=a*n+b*n^3 to prominent partials below 13.5 kHz. Test only predicted {low}–{high} kHz partials. Require a local peak within 1.5 bins, 10 dB above neighboring bins and 6 dB above the same frequency late in the same file. Require detection in two disjoint early windows. Relative levels use Hann-peak interpolation and the strongest partial below 5 kHz in the same window. The late window contains residual note and equipment noise.",
                  scope="Two high notes from one bridge pickup and one matched close microphone. DI amplitudes include the instrument, DI box and recording input. No audibility, universal cabinet response or Renegade hardware measurement follows.",
                  factory_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),rows=rows)
    if center_kHz == 20:
        result["interpretation"] = ("No detection in both windows means no qualifying repeated line. The longer "
                                    "extrapolation of the lower-partial fit can miss a bent or fast-decaying upper partial. "
                                    "The test also does not attribute broadband attack energy to an individual note.")
    output = Path(__file__).resolve().parents[1]/"simulation"/f"guitar-{center_kHz}khz-recordings.json"
    output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--center-khz",type=int,choices=(16,20),default=16)
    args = parser.parse_args()
    main(args.cache, args.center_khz)
