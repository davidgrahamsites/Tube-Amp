"""Apply the FB-501 gate resistance to the second and reserve cutoffs only."""
import re
def replace_gate(net,resistance):
    def change(match):return match.group(1)+str(resistance)
    out,n=re.subn(r'(?mi)^(R(?:4)?gate3\s+\S+\s+\S+\s+)[0-9.]+$',change,net)
    assert n==2,n
    return out
