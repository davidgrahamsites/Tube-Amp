"""Apply a run-local overlay. Keep all previous evidence and source decks intact."""
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
import circuit as c
import direct,steady

@contextmanager
def changed():
    ordinary=c.divider.edit
    def apply(deck):
        revised=ordinary(deck)
        assert revised.count('RB1 IN RBMID 74850.0')==1
        return c.feeds(revised)
    with patch.object(c.divider,'edit',apply),patch.object(direct,'STORE',c.STORE):
        yield

def stamp(*files):
    cases=c.STORE/'screen.json'
    tested=c.ph.read(cases)
    assert tested['total']==6000 and tested['steady_comparisons_clear']
    paths=[cases,c.STORE/'stock.json',Path(__file__),Path(c.__file__),*[Path(q)for q in files]]
    sources={q.name:c.ph.sha(q)for q in paths}
    assert len(sources)==len(paths)
    return dict(bias_feed_ohm=[c.NOM,c.NOM],bias_source=sources,
                additional_load=False,comparison='232 and 48890 with both 198000 reference feeds')
