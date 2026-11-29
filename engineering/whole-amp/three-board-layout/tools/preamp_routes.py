"""Check board continuity through the clean and drive preamps and their K1 ground return."""

def verify(pads, network):
    """Measure the downstream clean/drive groups and the ground return to K1."""
    from copper_paths import shortest
    groups = {
        'CL_IN': ('R2.1', 'JM008.1'),
        'DR_IN': ('JM023.1', 'R10.1'),
        'DR_G2': ('R13.2', 'R14.1'),
        'DR_G3': ('JM020.1', 'R18.2', 'R19.1'),
        'CL_K1': ('R3.1', 'JM009.1'),
        'DR_K1': ('R11.1', 'JM024.1'),
        'DR_K2': ('R16.1', 'JM025.1'),
        'DR_TREBLE_TOP': ('JM030.1', 'C15.2'),
        'GND': ('K1.13', 'C7.2', 'C14.2', 'C10.2', 'R43.2'),
    }
    lengths = {}
    for net, (source, *targets) in groups.items():
        start = tuple(source.split('.'))
        for target in targets:
            end = tuple(target.split('.'))
            assert pads[start][0][0] == pads[end][0][0] == net
            lengths[f'{source} to {target}'] = shortest(pads, network, start, end)
    return lengths
