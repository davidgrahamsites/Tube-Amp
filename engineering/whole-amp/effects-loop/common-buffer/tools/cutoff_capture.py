"""CB-105. Reduce an exported cutoff waveform without treating a simulation as a bench reading."""
import argparse
import csv
from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
import json
from math import isfinite
from pathlib import Path

FIELDS=('time_s','raw_V','pa_V','feed_A')


@dataclass(frozen=True)
class Limits:
    channel: str
    trip: float
    trip_error: float
    raw_error: float
    pa_error: float
    current_error: float
    interval_error: float
    off_limit: float
    min_drive: float = None
    off_dwell: float = None
    max_gap: float = None


def reduce_trace(rows, limits):
    if limits.channel not in ('raw_V','pa_V'):
        raise ValueError('Select raw_V or pa_V as the trigger channel')
    allowances=(limits.trip_error,limits.raw_error,limits.pa_error,limits.current_error,limits.interval_error)
    if not all(isfinite(x) and x>=0 for x in allowances) or not isfinite(limits.trip) or limits.trip<=0:
        raise ValueError('Supply finite positive trip voltage and nonnegative instrument uncertainties')
    if not isfinite(limits.off_limit) or limits.off_limit<=0:
        raise ValueError('Supply the independently established positive open-current ceiling')
    if limits.min_drive is not None and (not isfinite(limits.min_drive) or limits.min_drive<=0):
        raise ValueError('Use a finite positive fixture drive margin')
    for value in (limits.off_dwell,limits.max_gap):
        if value is not None and (not isfinite(value) or value<=0):
            raise ValueError('Use finite positive dwell and sample-gap limits')
    if len(rows)<4 or any(not isfinite(row[k]) for row in rows for k in FIELDS):
        raise ValueError('Need at least four finite samples on every channel')
    times=[r['time_s'] for r in rows]
    widths=[b-a for a,b in zip(times,times[1:])]
    if not all(dt>0 for dt in widths):
        raise ValueError('Sample times must increase strictly')
    err=limits.raw_error if limits.channel=='raw_V' else limits.pa_error
    threshold=limits.trip-limits.trip_error
    # Start at the sample BEFORE the first possible crossing. Require both a
    # known-low pretrigger state and a definitely crossed threshold in this record.
    crossing=next((i for i,r in enumerate(rows) if r[limits.channel]+err>=threshold),None)
    confirmed=next((i for i,r in enumerate(rows) if r[limits.channel]-err>=limits.trip+limits.trip_error),None)
    if not crossing or confirmed is None:
        raise ValueError('Missing a confirmed rising threshold crossing or pretrigger baseline')
    first=crossing-1
    current=[r['feed_A'] for r in rows]
    if not any(i-limits.current_error>limits.off_limit for i in current[first:]):
        raise ValueError('No confirmed forward conduction during this event')
    uncertain_on=[i for i in range(first,len(rows)) if abs(current[i])+limits.current_error>limits.off_limit]
    last=uncertain_on[-1]
    # Two endpoints below the ceiling establish a visible final interval. Use
    # the last crossing so a reopening cannot shorten the reported duration.
    off=last+1 if last+2<len(rows) else None
    latest=(times[off]-times[first]+limits.interval_error) if off is not None else None
    definite_on=[i for i in range(confirmed,len(rows)) if current[i]-limits.current_error>limits.off_limit]
    earliest=max(0.,times[definite_on[-1]]-times[confirmed]-limits.interval_error) if definite_on else 0.
    headroom=[r['raw_V']-limits.raw_error-r['pa_V']-limits.pa_error for r in rows]
    reverse=any(i+limits.current_error < -limits.off_limit for i in current[first:])
    first_off=next((i for i in range(first,len(rows)) if abs(current[i])+limits.current_error<=limits.off_limit),None)
    resumed=next((i for i in definite_on if first_off is not None and i>first_off),None)
    # A late forward-current sample under drive proves failure even if power is
    # subsequently removed. A pass needs a continuous, settled observation.
    timeout=next((i for i in definite_on if times[i]-times[confirmed]-limits.interval_error>.01
                  and limits.min_drive is not None and headroom[i]>limits.min_drive),None)
    dwell_end=None
    settled_open=None
    if off is not None and limits.off_dwell is not None and limits.max_gap is not None:
        run_start=None
        for i in range(off,len(rows)):
            if limits.min_drive is None or headroom[i]<=limits.min_drive:
                run_start=None
                continue
            if run_start is None or widths[i-1]+limits.interval_error>limits.max_gap:
                run_start=i
            if times[i]-times[run_start]-limits.interval_error>=limits.off_dwell:
                dwell_end=i
                settled_open=run_start
                break
    end_of_proof=timeout if timeout is not None else (dwell_end if dwell_end is not None else len(rows)-1)
    drive=min(headroom[first:end_of_proof+1])
    qualified=None if limits.min_drive is None else drive>limits.min_drive
    in_time=None
    if timeout is not None:
        in_time=False
    elif (qualified and definite_on and not reverse and off is not None and settled_open==off
          and latest<=.01 and max(widths[first:dwell_end])+limits.interval_error<=limits.max_gap):
        in_time=True
    allowed_pa=max(r['pa_V'] for r in rows)+limits.pa_error
    q=sum(dt*(max(0.,current[i]+limits.current_error)+max(0.,current[i+1]+limits.current_error))/2
          for i,dt in enumerate(widths) if i>=first)
    return dict(trigger_channel=limits.channel,earliest_crossing_bracket_start_s=times[first],
        max_sample_interval_s=max(widths),measured_peak_PA_V=max(r['pa_V'] for r in rows),
        peak_PA_with_voltage_error_V=allowed_pa,PA_margin_to_350_V=350-allowed_pa,
        off_ceiling_A=limits.off_limit,observed_off_s=times[off] if off is not None else None,
        remaining_record_after_off_s=times[-1]-times[off] if off is not None else None,
        elapsed_lower_s=earliest,elapsed_upper_s=latest,interruption_within_10ms=in_time,
        confirmed_crossing_bracket_end_s=times[confirmed],minimum_drive_lower_V=drive,
        drive_observation_end_s=times[end_of_proof],source_challenge_sustained=qualified,
        settled_open_by_s=times[dwell_end] if dwell_end is not None else None,
        confirmed_forward_after_off_s=times[resumed] if resumed is not None else None,
        reverse_current_observed=reverse,
        sampled_peak_below_350V=allowed_pa<350,
        positive_charge_with_current_error_C=q,observed_window_s=times[-1]-times[first])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv',type=Path)
    parser.add_argument('--origin',choices=('bench','simulation'),required=True)
    parser.add_argument('--unit',required=True,help='Unit and revision, or simulation deck identifier')
    parser.add_argument('--channel',choices=('pa_V','raw_V'),required=True)
    for flag in ('trip','trip-error','raw-error','pa-error','current-error','interval-error','off-limit'):
        parser.add_argument('--'+flag,type=float,required=True)
    parser.add_argument('--min-drive',type=float,help='Independently established raw-to-PA headroom in volts required to demonstrate interruption')
    parser.add_argument('--off-dwell',type=float,help='Required qualified off-state observation in seconds')
    parser.add_argument('--max-gap',type=float,help='Largest permitted sample interval in seconds')
    args=parser.parse_args()
    content=args.csv.read_bytes()
    reader=csv.DictReader(StringIO(content.decode('utf-8-sig')))
    if not reader.fieldnames or not set(FIELDS).issubset(reader.fieldnames) or len(set(reader.fieldnames))!=len(reader.fieldnames):
        parser.error('CSV needs unique time_s, raw_V, pa_V and feed_A columns')
    limits=Limits(args.channel,args.trip,args.trip_error,args.raw_error,args.pa_error,args.current_error,
                  args.interval_error,args.off_limit,args.min_drive,args.off_dwell,args.max_gap)
    try:
        rows=[{k:float(row[k]) for k in FIELDS} for row in reader]
        result=reduce_trace(rows,limits)
    except (TypeError,ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(dict(origin=args.origin,unit=args.unit,source_sha256=sha256(content).hexdigest(),
          limits=vars(limits),samples=len(rows),metrics=result),indent=2))


if __name__=='__main__':
    main()
