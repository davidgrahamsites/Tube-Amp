"""Separate a detector replay check from a comparison with earlier SPICE samples."""
import numpy as np
import onset

# Keep the original acceptance interval even if the new transient has a different signature.
ARCHIVE_A=1.e-7
CONTROL_A=1.e-10


def compare(folder,line,period,steps,archive,prior,narrow,limits):
    original,=[r for r in archive['runs'] if (r['line_V'],r['period_ms'],r['steps'])==(line,period,steps)]
    assert period>400 and not archive['release'] and not archive['hardware_verified']
    current=onset.run(folder,line,period,steps)
    assert all(current[k]==original[k]for k in ('fixture','hz','line_V','period_ms','steps'))
    assert set(narrow)==set(prior)==set(limits)
    anchor=original['summary']['high']
    fresh=current['summary']['high']
    assert all(anchor[k]==prior[k] for k in limits)
    error={k:narrow[k]-anchor[k]for k in limits}
    same={k:narrow[k]-fresh[k]for k in limits}
    assert max(map(abs,same.values()))<CONTROL_A,same
    eq=current['sha256']==original['sha256']
    if eq:assert max(map(abs,error.values()))<ARCHIVE_A
    def compare_record(key):
        rows=lambda x:{(p['phase'],p['skew_s'],p['half']):p for p in x['cases'] if p['corner']==key}
        old=rows(original)
        new=rows(current)
        assert len(old)==len(new)==12 and old.keys()==new.keys()
        for row in new.values():
            assert all(np.isfinite(row[k])for k in limits)
        return dict(max_abs_per_trace_A={k:max(abs(old[j][k]-new[j][k])for j in old)for k in limits},
            threshold_changes=[dict(phase=j[0],skew_s=j[1],half=j[2],measurement=k,
                     previous_A=old[j][k],new_A=new[j][k])for j in old for k,bound in limits.items()
                     if (old[j][k]>=bound)!=(new[j][k]>=bound)],
            old_summary=original['summary'][key],new_summary=current['summary'][key])
    return dict(archive_sha256=original['sha256'],current_sha256=current['sha256'],
           fixture=original['fixture'],same_archive=eq,archive_tolerance_A=ARCHIVE_A,
           archive_difference_A=error,archive_match=all(abs(v)<ARCHIVE_A for v in error.values()),
           missed=[k for k,v in error.items()if abs(v)>=ARCHIVE_A],
           direct_tolerance_A=CONTROL_A,direct_difference_A=same,
           all_cases={k:compare_record(k)for k in original['summary']},
           release=False,hardware_verified=False,operation_authorized=False,
           scope='Reprocess the current circuit samples through the original detector. Keep every miss against the previous waveform. A shared fixture confirms the circuit text only. Compare all four sensor assumptions. No safe repeat time follows.')
