"""Bound U4 junction temperature with its grounded tab on an isolated SK 624."""
from hashlib import sha256
import json

from reservoir_delivery import RESULTS


def main():
    feed = RESULTS/'fused-bank-feed.json'
    scenarios = json.loads(feed.read_bytes())['scenarios']
    by_name = {s['name']:s for s in scenarios}
    original, improved = [by_name[n] for n in ('heat at existing sink','heat at improved sink')]
    assert original['U4_sink_to_air_K_W']==2.1 and improved['U4_sink_to_air_K_W']==1.65
    # Only the U4 self term is changed in the two independent solver runs.
    # Its junction temperature is affine in sink + contact resistance for
    # each fixed power vector. Interpolating two maxima is a conservative bound.
    joint_old, joint_new = .75,.45
    fraction = (joint_old-joint_new)/(2.10-1.65)
    pairs = []
    for a,b in zip(original['rows'],improved['rows'],strict=True):
        assert a['deck_sha256']==b['deck_sha256']
        hi = a['feed_trials']['7.8']['junction_C']['U4']
        lo = b['feed_trials']['7.8']['junction_C']['U4']
        pairs.append(dict(deck_sha256=a['deck_sha256'],source_C=hi,improved_sink_C=lo,
                          direct_joint_upper_C=(1-fraction)*hi+fraction*lo))
    limit=max(s['direct_joint_upper_C'] for s in pairs)
    report=dict(checkpoint='CB-147',input_sha256=sha256(feed.read_bytes()).hexdigest(),
                sink='Fischer SK 624 75 SA, U4 only; insulated sink supports preserve the single ground bond',
                U4_tab='GND per ADI LT3086 T7 pin drawing',sources=['https://www.analog.com/media/en/technical-documentation/data-sheets/lt3086.pdf'],
                assumed_contact_K_W=joint_new,assumed_installed_sink_K_W=2.10,air_C=70,feed_ohm=7.8,
                upper_C=limit,margin_to_97_C=97-limit,
                scope='Machined seat, single grease film and pressure must meet the total joint target. The mounting screw and sink must both stay isolated from chassis; no second signal-common bond. Omits eFuse-to-U4 transfer and socket contact losses. Existing PA340 rear recess is separate.',
                rows=pairs)
    (RESULTS/'regulator-bare-tab.json').write_text(json.dumps(report,indent=2)+'\n')
    print(limit,97-limit)


if __name__=='__main__':
    main()
