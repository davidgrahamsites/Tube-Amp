"""Refresh only the local audio links. Leave all lessons, transcripts, online cues and source names intact."""
import argparse
from hashlib import sha256
from html import escape, unescape
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

ROOT=Path(__file__).resolve().parents[1]
BODY=ROOT/'index.html'
STATUS='<p id="availability">'
ARTICLE=re.compile(r'<article id="t(\d+)">.*?</article>',re.S)
LINK=re.compile(r'<a href="(file:[^"]+\.m4a#t=[^"]+)">(Local audio[^<]+)</a>')
MISSING=re.compile(r'<span data-audio-cue="([0-9.]+)">(Local audio[^<]+) · unavailable</span>')


def verified(p,key):
    if not p.is_file():return False
    digest=sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):digest.update(chunk)
    return digest.hexdigest()==key


def access(src,key,ref):
    """Keep a time cue when a recording is absent. Never activate an unverified audio file."""
    links=LINK.findall(src)
    missing=MISSING.findall(src)
    assert len(links)+len(missing)==1,ref['topic']
    if links:
        url,label=links[0]
        parts=urlsplit(unescape(url))
        assert Path(unquote(parts.path)).name==ref['file']
        cue=parts.fragment[2:]
        match=LINK
    else:
        cue,label=missing[0]
        match=MISSING
    assert re.fullmatch(r'\d+(?:\.\d+)?',cue) and 0<=float(cue)<=ref['duration_seconds']
    assert escape(ref['original_video'],quote=True) in src and ('href="'+ref['transcript']+'"') in src
    ok=verified(key,ref['sha256'])
    if ok:
        replacement=f'<a href="{key.as_uri()}#t={cue}">{label}</a>'
    else:
        replacement=f'<span data-audio-cue="{cue}">{label} · unavailable</span>'
    return match.sub(lambda _:replacement,src),ok


def render(s,m):
    entries={row['topic']:row for row in m['recordings']}
    assert len(entries)==len(m['recordings'])
    seen=set()
    ready=[]
    def update(part):
        topic=int(part[1])
        assert topic not in seen
        seen.add(topic)
        row=entries[topic]
        assert verified(ROOT/row['transcript'],row['transcript_sha256']),row['transcript']
        new,ok=access(part[0],Path(m['source_folder'])/row['file'],row)
        if ok:ready.append(topic)
        return new
    s=ARTICLE.sub(update,s)
    assert seen==set(entries)
    note=(STATUS+f'{len(seen)} transcripts passed the file check. '
          f'{len(ready)} of {len(seen)} local recordings matched the source manifest. '
          'Use the transcript or the linked video when local audio is unavailable.</p>')
    if STATUS in s:
        assert s.count(STATUS)==1
        s=re.sub(re.escape(STATUS)+'.*?</p>',lambda _:note,s,count=1)
    else:
        marker='<nav aria-label="Lesson groups">'
        assert s.count(marker)==1
        s=s.replace(marker,note+'\n'+marker)
    return s,len(seen),len(ready)


def run():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true')
    args=ap.parse_args()
    m=json.loads((ROOT/'manifest.json').read_text())
    before=BODY.read_text()
    page,total,ready=render(before,m)
    assert page==render(page,m)[0]
    assert re.findall('href="https:[^"]+"',page)==re.findall('href="https:[^"]+"',before)
    if args.write and page!=before:BODY.write_text(page)
    elif not args.write and page!=before:raise SystemExit('Recording availability changed. Run with --write to refresh the course index.')
    print(total,'verified transcripts,',ready,'verified local audio links,',total-ready,'inactive cues')


if __name__=='__main__':run()
