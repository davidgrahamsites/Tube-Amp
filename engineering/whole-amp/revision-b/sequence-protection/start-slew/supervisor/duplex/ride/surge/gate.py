"""Exercise the prior contactor proof with a new inhibit before its supply permission."""
import runpy
from itertools import product

QUALIFY_MS = 10200
MIN_RELEASE = 60


def run(source):
    old = runpy.run_path(str(source))
    assert old["OFF_PROOF_MS"] == MIN_RELEASE and old["STAGE_LIMIT_MS"] == 80
    assert old["STABLE_MS"] == 5
    failures = {"held","low_24","lost_permit","weld_1","weld_2","open_1","open_2","dead_1","dead_2"}
    cases = sorted(failures | {"normal","gap","held_return","fresh_return"})
    results = []
    for name, make, release in product(cases,[20,40],[10,40]):
        prior = old["Interlock"]()
        pair = [old["Contactor"](make,release) for _ in range(2)]
        age = 0
        runs = []
        energize = []
        stale = False
        state = "off"
        supplied = False
        trip = 11200
        duration = 22000 if "return" in name else 11500
        for ms in range(duration):
            # Time zero is the manual switch. A late 24 V rise and all other
            # proofs are imposed here. Pilot charging has to finish before age runs.
            line = not (name in {"held_return","fresh_return"} and trip<=ms<trip+25)
            rail = name!="low_24" and ms>=530
            charged = ms>=600
            valid = line and rail and charged and name!="lost_permit"
            if name=="gap" and ms==10500:
                valid=False
            age = age+1 if valid else 0
            qualified = age>=QUALIFY_MS
            request = ms>=10880 or name=="held"
            if name=="fresh_return" and trip<=ms<21650:
                request=False
            commands = old["COMMANDS"].get(prior.state,(False,False))
            for i,k in enumerate(pair,1):
                k.step(qualified and commands[i-1] and name!=f"dead_{i}", name==f"weld_{i}")
            mirrors = [k.mirror and name!=f"open_{j}" for j,k in enumerate(pair,1)]
            present=all(k.closed for k in pair)
            if present and not supplied:
                energize.append(ms)
                stale |= not qualified
            supplied=present
            prior.tick(qualified,request,not valid,mirrors,present)
            if prior.state=="run" and state!="run":
                runs.append(ms)
            state=prior.state
        expected=2 if name=="fresh_return" else int(name in {"normal","held_return"})
        assert not stale and len(runs)==len(energize)==expected, (name,make,release,runs,energize)
        if runs:
            assert energize[0]>10880
        if len(runs)==2:
            assert energize[-1] - trip > 10000
        results.append((name,make,release,energize,runs))
    # Independent adverse control. Power returns before both contacts open.
    # A low gate command cannot open contacts retroactively.
    gaps=[]
    for loss, delay in product((1,5,15,20,25,40,60),(10,20,40)):
        pair=[old["Contactor"](35,delay) for _ in range(2)]
        for k in pair:
            for _ in range(40):
                k.step(True,False)
            for _ in range(loss):
                k.step(False,False)
        if all(k.closed for k in pair):
            gaps.append([loss,delay])
    return dict(qualify_ticks=QUALIFY_MS, earliest_s=(QUALIFY_MS-1)/1010,
                cases=len(results), no_start=sum(not r[3] for r in results),
                starts=sum(len(r[3]) for r in results), earliest_main_ms=min(r[3][0] for r in results if r[3]),
                fresh_earliest_ms=min(r[3][-1] for r in results if len(r[3])==2),
                quick_restores=21, live_returns_gap_release_ms=gaps)

