"""Format shared measurement and slope table rows for local HTML reports."""
from html import escape
from pathlib import Path


def signed(n, digits=4):
    return f'{n:+.{digits}f}'.replace('-', '−')


def db(n):
    return f'{n:.4f}'.replace('-', '−')


def record(row, check):
    folder = Path(check['directory'])
    frames = folder / 'readings'
    files = [(folder/'fits.csv','Fits'), (frames/'1-4-50mV-5ms-100Hz.png','100 Hz'),
             (frames/'1-1-50mV-5ms-1000Hz.png','1 kHz'), (folder/'readings.log','Log'),
             (frames/'after.json','Outputs'), (frames/'off.png','Off screen')]
    links = ' · '.join(f'<a href="{escape(p.as_uri())}">{label}</a>' for p,label in files)
    return (f'<tr><th>{row["run"]}</th><td>{row["start_utc"][11:19]}</td>'
            f'<td>{row["elapsed_min"]:.2f}</td><td>{row["rms100"]:.4f}</td>'
            f'<td>{row["rms1000"]:.4f}</td><td><b>{db(row["level_dB"])}</b></td>'
            f'<td>{db(row["ac_rms_dB"])}</td><td class="links">{links}</td></tr>')


def segment_line(s):
    return (f'<tr><th>{s["first"]}–{s["last"]}</th><td>{s["span_min"]:.2f}</td>'
            f'<td>{db(s["mean_dB"])}</td><td>{signed(s["change_dB"])}</td>'
            f'<td>{signed(s["slope_dB_per_min"],6)}</td></tr>')
