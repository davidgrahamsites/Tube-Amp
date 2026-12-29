"""Timed reference for proving both primary contactors before enabling the charge sequence."""
from dataclasses import dataclass
from itertools import product
import json
from pathlib import Path

RESULT = Path(__file__).resolve().parents[1]/'simulation/primary-start-proof.json'
OFF_PROOF_MS = 60
STABLE_MS = 5
STAGE_LIMIT_MS = 80
COMMANDS = {'test_k2': (False, True), 'pick_k1': (True, False),
            'pick_pair': (True, True), 'run': (True, True)}


@dataclass
class Interlock:
    state: str = 'off'
    age: int = 0
    stable: int = 0

    def enter(self, state):
        self.state, self.age, self.stable = state, 0, 0

    def tick(self, supply, request, trip, mirrors, main):
        if not supply or trip:
            self.enter('off')
            return
        self.age += 1
        if self.state == 'off':
            resting = not request and all(mirrors) and not main
            self.stable = self.stable + 1 if resting else 0
            if self.stable >= OFF_PROOF_MS:
                self.enter('ready')
            return
        if self.state == 'ready':
            if not all(mirrors) or main:
                self.enter('off')
            elif request:
                self.enter('test_k2')
            return
        if not request:
            self.enter('off')
            return
        m1, m2 = mirrors
        if self.state == 'run':
            if m1 or m2:
                self.enter('off')
            # Main-only loss in RUN belongs to the existing bypass-clear logic.
            return
        if self.state == 'test_k2':
            valid, proven, following = m1 and not main, not m2, 'release_k2'
        elif self.state == 'release_k2':
            valid, proven, following = m1 and not main, m2, 'pick_k1'
        elif self.state == 'pick_k1':
            valid, proven, following = m2 and not main, not m1, 'pick_pair'
        elif self.state == 'pick_pair':
            valid, proven, following = not m1, not m2 and main, 'run'
        else:
            raise ValueError(self.state)
        self.stable = self.stable + 1 if proven else 0
        if not valid:
            self.enter('off')
        elif self.stable >= STABLE_MS:
            self.enter(following)
        elif self.age >= STAGE_LIMIT_MS:
            self.enter('off')


@dataclass
class Contactor:
    make: int
    release: int
    last_drive: bool = False
    age: int = 0
    closed: bool = False
    mirror: bool = True

    def step(self, drive, weld):
        if weld:
            self.closed, self.mirror = True, False
            return
        self.age = self.age + 1 if self.last_drive == drive else 1
        self.last_drive = drive
        if drive:
            if self.age >= self.make - 3:
                self.mirror = False
            if self.age >= self.make:
                self.closed = True
        else:
            if self.age >= self.release:
                self.closed = False
            if self.age >= self.release + 3:
                self.mirror = True


def simulate(fault='none', make=(35, 35), release=(15, 15), sense_delay=8):
    switches = [Contactor(m, r) for m, r in zip(make, release)]
    seq = Interlock()
    events, run_edges = [], []
    first_power = last_power = None
    main_seen = last_main = False
    main_age = 0
    run_with_bad_permission = False
    trip_at = 335
    staged_loss = {'loss_test_k2':'test_k2', 'loss_release_k2':'release_k2',
                   'loss_pick_k1':'pick_k1', 'loss_pick_pair':'pick_pair', 'loss_run':'run'}
    power_loss_at = None
    for t in range(760):
        if fault in staged_loss and seq.state == staged_loss[fault] and power_loss_at is None:
            power_loss_at = t
        supply = power_loss_at is None or not power_loss_at <= t < power_loss_at + 15
        request = t >= 75
        if fault == 'held_boot':
            request = True
        if fault in ('fresh_request','too_short_off','run_weld_1','run_weld_2','run_driver_1','run_driver_2','both_weld_run'):
            off_length = 30 if fault == 'too_short_off' else 100
            request = request and not 395 <= t < 395+off_length
        trip = (fault in ('held_trip','fresh_request','too_short_off','run_weld_1','run_weld_2',
                          'run_driver_1','run_driver_2','both_weld_run') and trip_at <= t < trip_at+10)
        commands = COMMANDS.get(seq.state,(False, False))
        for index, (switch, command) in enumerate(zip(switches, commands), 1):
            stuck = fault == f'driver_{index}' or (fault == f'run_driver_{index}' and t >= 330)
            weld = fault == f'weld_{index}' or (fault in (f'run_weld_{index}','both_weld_run') and t >= 330)
            switch.step(supply and (stuck or command) and fault != f'dead_coil_{index}', weld)
        main = all(k.closed for k in switches)
        if fault == 'no_feed' or (fault == 'main_only_loss' and 333 <= t < 353):
            main = False
        if main:
            if first_power is None:
                first_power = t
            last_power = t
        main_age = main_age + 1 if main == last_main else 1
        last_main = main
        if main_age >= sense_delay:
            main_seen = main
        mirrors = [k.mirror for k in switches]
        for i in range(2):
            if fault == f'wire_open_{i+1}':
                mirrors[i] = False
            if fault == f'wire_short_{i+1}':
                mirrors[i] = True
        if fault == 'crossed_mirrors':
            mirrors.reverse()
        indication = main_seen
        if fault == 'voltage_stuck_high':
            indication = True
        elif fault == 'voltage_stuck_low':
            indication = False
        previous = seq.state
        seq.tick(supply,request,trip,mirrors,indication)
        if seq.state != previous:
            events.append([t,seq.state])
            if seq.state == 'run':
                run_edges.append(t)
                run_with_bad_permission |= not main or any(mirrors) or not supply or trip
    assert not run_with_bad_permission
    return dict(fault=fault,run_ms=run_edges,first_power_ms=first_power,last_power_ms=last_power,
                loss_ms=power_loss_at,transitions=events)


if __name__ == '__main__':
    cases = []
    for m1,m2,r1,r2,d in product((30,40),(30,40),(10,40),(10,40),(1,20)):
        result = simulate(make=(m1,m2),release=(r1,r2),sense_delay=d)
        assert len(result['run_ms']) == 1
        cases.append(dict(make_ms=[m1,m2],release_ms=[r1,r2],pickup_ms=d,run_ms=result['run_ms'][0]))
    permanent = [f'{kind}_{i}' for kind in ('weld','driver','wire_open','wire_short','dead_coil') for i in (1,2)]
    isolated = permanent + ['crossed_mirrors','voltage_stuck_high','held_boot']
    faults = isolated + ['voltage_stuck_low','no_feed','held_trip','fresh_request','too_short_off',
                         'main_only_loss','run_weld_1','run_weld_2','run_driver_1','run_driver_2',
                         'both_weld_run','loss_test_k2','loss_release_k2','loss_pick_k1','loss_pick_pair','loss_run']
    tests = {name:simulate(name) for name in faults}
    for name in isolated:
        assert not tests[name]['run_ms'] and tests[name]['first_power_ms'] is None, name
    for name in ('voltage_stuck_low','no_feed'):
        assert not tests[name]['run_ms'] and tests[name]['last_power_ms'] != 759, name
    for name in ('held_trip','too_short_off','run_weld_1','run_weld_2','run_driver_1','run_driver_2'):
        assert len(tests[name]['run_ms']) == 1 and tests[name]['last_power_ms'] < 395, name
    for name,r in tests.items():
        if name.startswith('loss_'):
            assert r['loss_ms'] is not None and all(t < r['loss_ms'] for t in r['run_ms'])
            assert r['last_power_ms'] is None or r['last_power_ms'] < r['loss_ms'] + 50
    assert len(tests['fresh_request']['run_ms']) == 2
    assert tests['main_only_loss']['transitions'][-1][1] == 'run'
    assert len(tests['both_weld_run']['run_ms']) == 1 and tests['both_weld_run']['last_power_ms'] == 759
    RESULT.write_text(json.dumps(dict(checkpoint='CB-293',hardware_verified=False,tick_ms=1,
        off_proof_ms=OFF_PROOF_MS,stable_ms=STABLE_MS,stage_limit_ms=STAGE_LIMIT_MS,
        request_ms=75,corners=cases,faults=list(tests.values())),indent=2)+'\n')
