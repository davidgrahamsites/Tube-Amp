"""Offline Scope Link design reference. No serial device, driver or USB access."""
from enum import Enum, auto

# On the wire coil 0 is the low bit. K1-K2 text order is the reverse.
OHMS = {0:16, 1:8, 3:4}
class Step(Enum):
    READ = auto()
    ECHO = auto()
    REMOVE_DRIVE_AND_MEASURE = auto()
    LOCKED = auto()

class Trial:
    """Consume simulated replies. A new trial requires an independently verified start."""
    def __init__(self, measured, requested, permitted):
        self.state, self.target = measured, requested
        self.step = Step.READ if permitted and measured in OHMS and requested in OHMS else Step.LOCKED
        self.command = None

    def fail(self):
        self.command, self.step = None, Step.LOCKED

    def reply(self, note, permitted):
        if not permitted:
            return self.fail()
        if self.step == Step.ECHO:
            if self.command != note:
                return self.fail()
            coil, closed = note
            self.state = (self.state | (1 << coil)) if closed else (self.state & ~(1 << coil))
            self.command, self.step = None, Step.READ
        elif self.step == Step.READ and note == self.state:
            if self.state == self.target:
                self.step = Step.REMOVE_DRIVE_AND_MEASURE
            else:
                coil = int(self.state == 3 or (self.state == 1 and self.target == 3))
                self.command = (coil, self.target > self.state)
                self.step = Step.ECHO
        else:
            self.fail()

def test():
    for start in OHMS:
        for end in OHMS:
            model = Trial(start,end,True)
            before = start
            actions = []
            for _ in range(5):
                if model.step == Step.READ:
                    model.reply(before,True)
                elif model.step == Step.ECHO:
                    coil, closed = model.command
                    actions.append((coil,closed))
                    before = before ^ (1 << coil)
                    assert before in OHMS and bool(before & (1 << coil)) == closed
                    model.reply((coil,closed),True)
                else:
                    break
            assert model.step == Step.REMOVE_DRIVE_AND_MEASURE
            assert before == end and len(actions) == bin(start ^ end).count('1')
            assert model.command is None
            assert Trial(start,end,False).step == Step.LOCKED
    for event in ('invalid','stale','wrong echo','lost permit','timeout','reconnect'):
        model = Trial(0,3,True)
        model.reply(2 if event == 'invalid' else 0,True)
        if event == 'stale':
            model.reply((0,True),True)
            model.reply(0,True)
        elif event == 'wrong echo':
            model.reply((1,True),True)
        elif event == 'lost permit':
            model.reply((0,True),False)
        elif event in ('timeout','reconnect'):
            model.fail()
        assert model.step == Step.LOCKED and model.command is None
        model.reply(0,True)
        assert model.step == Step.LOCKED
    print("9/9 simulated routes and 6/6 lockouts passed. No hardware communication.")

if __name__ == '__main__':
    test()
