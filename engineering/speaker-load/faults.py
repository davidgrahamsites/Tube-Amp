"""One active element opens, nominal resistance, no common-path or thermal model."""
from math import inf, isclose
from verify import BANKS, SETTINGS

def ohms(strings):
    return 1/sum(1/sum(row) for row in strings) if strings else inf

def evaluate(rows):
    n = opened = hidden = 0
    for target, strings in rows.items():
        assert isclose(ohms(strings),target)
        for i, string in enumerate(strings):
            for _ in string:
                n += 1
                r = ohms(strings[:i]+strings[i+1:])
                opened += r == inf
                hidden += abs(r/target-1) <= .05
    return n, opened, hidden

if __name__ == '__main__':
    single = {r:[[r]] for r in SETTINGS}
    five = {r:[[8,8] if b != 2 else [8] for b in enabled] for r,enabled in SETTINGS.items()}
    array = {r:[[10]*n for b in enabled for n in BANKS[b]] for r,enabled in SETTINGS.items()}
    twin = {r:[[2*r],[2*r]] for r in SETTINGS}
    for name, rows, want in [('single',single,(3,3,0)),('five',five,(11,2,0)),
                             ('array',array,(444,0,104)),('twin',twin,(6,0,0))]:
        result = evaluate(rows)
        assert result == want, result
        print(name,'cases, complete opens, still within 5%',result)
