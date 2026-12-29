"""TI model fixtures for the held detector supply and three voltage senses."""

from hashlib import sha256

from held_logic_reset import MODEL_HASH
from u4_current_limit import MODULE, measures

LIBRARIES = {
    "TPS70950": (
        "43955f0addc7b942ecedf829dd42bd233cba312a82fb92ab391d503477057ae7",
        "sbvm527",
    ),
    "TPS3780A": (
        "b9f87e16b0f09af7039abe2b86fc9ca1be90ddef747bfe96bf1deee116c2077c",
        "sbvm491",
    ),
    "TPS3808G01": (MODEL_HASH, "slim038"),
}


def prepare(paths, folder, names=tuple(LIBRARIES)):
    models = []
    for name, path in zip(names, paths, strict=True):
        signature, _ = LIBRARIES[name]
        b = path.read_bytes()
        assert sha256(b).hexdigest() == signature
        if name == "TPS3808G01":
            lines = b.splitlines(keepends=True)
            remove = [s for s in lines if s.startswith(b"+ERROR=")]
            assert len(remove) == 9 and all(
                s.strip()
                in {
                    b"+ERROR={ERROR(" + v + b'==0,"ZERO VALUED COMPONENT")}'
                    for v in (b"1", b"0.7", b"0.3")
                }
                for s in remove
            )
            b = b"".join(s for s in lines if s not in remove)
        out = folder / (name + ".lib")
        out.write_bytes(b)
        models.append(out)
    return models


def measure_boundary(models, mode):
    if mode == "ldo":
        deck = f"""Regulator voltage and input current at the headroom boundary
.lib "{models[0]}"
Vfeed in 0 PWL(0 8 1m 8 3m 4.5 4m 4.5)
Ven en 0 1.15
X in 0 en out TPS70950
Rcap out cc .1
Cout cc 0 10u
Iload out 0 9m
.tran 0 4m 0 2u
"""
        measures_to_run = {
            "outstart": "FIND V(out) AT=.9m",
            "draw": "AVG -I(Vfeed) FROM=.6m TO=.9m",
            "outathead": "FIND V(out) WHEN V(in)=6.651 FALL=1",
            "outend": "FIND V(out) AT=3.9m",
        }
    else:
        rails = {"unheld": (4.75, 4.0), "held": (5.0, 4.50), "store": (9.0, 6.0)}
        deck = f'Supervisor boundary at each monitored rail\n.lib "{models[1]}"\n.lib "{models[2]}"\n'
        for name, (high, low) in rails.items():
            voltage = str(high)
            if name == mode:
                voltage = f"PWL(0 {high} 35m {high} 36m {low})"
            elif name == "unheld" and mode == "pullup recovery":
                voltage = (
                    f"PWL(0 {high} 33m {high} 33.001m {low} 36m {low} 36.001m {high})"
                )
            deck += f"V{name} {name} 0 {voltage}\n"
        deck += """Rah unheld ua 27.4k
Ral ua 0 10k
Rbh held ub 30.6k
Rbl ub 0 10k
Rch store uc 158k
Rcl uc 0 10k
Cc uc 0 100p
Xhead ok held held uc ct TPS3808G01
Xdual ua ub ok ok held 0 TPS3780A_TRANS
Rpull held ok 39k
Cload ok 0 100p
.tran 0 38m 0 5u
"""
        if mode == "pullup recovery":
            measures_to_run = {
                "low": "FIND V(ok) AT=35m",
                "ready": "FIND V(ok) AT=37.5m",
                "release": "WHEN V(ok)=3.5 RISE=1 TD=35m",
            }
        else:
            measures_to_run = {
                "ready": "FIND V(ok) AT=34m",
                "trip": "WHEN V(ok)=1.5 FALL=1 TD=34m",
                "source": f"FIND V({mode}) WHEN V(ok)=1.5 FALL=1 TD=34m",
                "reset": "FIND V(ok) AT=37m",
            }
    deck += "".join(
        f".meas TRAN {name} {expr}\n" for name, expr in measures_to_run.items()
    )
    return measures(deck, measures_to_run)
