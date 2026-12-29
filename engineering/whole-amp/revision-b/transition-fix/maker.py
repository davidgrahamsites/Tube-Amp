"""Public TI product index, titles and model links only. No account or forum post access."""
from pathlib import Path
from datetime import datetime,timezone
import json,sys,html,subprocess,re,hashlib

URL='https://www.ti.com/product/TPA3128D2'
DEST=Path(__file__).resolve().parent/'ti.json'


def sample():
    raw=subprocess.run(['curl','-fsSL','--max-time','15',URL],capture_output=True,check=True).stdout
    s=raw.decode()
    section=s.split('<ti-e2e-support-forums ')[1].split('</ti-e2e-support-forums>')[0]
    posts=json.JSONDecoder().raw_decode(html.unescape(section[section.index('[{'):]))[0]
    topics=[q for q in posts if q['entity']in ('1699220','618064','1706453')]
    urls=[u for u in re.findall(r'href="([^"]+)"',s)if re.search('pspice|ibis|tina-ti|spice-model',u,re.I)]
    assert len(topics)==3
    return dict(index=URL,checked=datetime.now(timezone.utc).isoformat(timespec='seconds'),
        sha=hashlib.sha256(raw).hexdigest(),possible_model_links=urls,seen=len(posts),
        topics={q['entity']:q['url']for q in topics},replies_reviewed=False,
        scope='The index alone gives no MUTE bias or clamp rating.')


if __name__=='__main__':
    if sys.argv[1:]!=['--sample']:raise SystemExit('Use --sample for one public product index')
    DEST.write_text(json.dumps(sample(),indent=1)+'\n')
