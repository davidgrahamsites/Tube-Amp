"""Interpolate the parallel resistance between the two static limits."""
def smooth(text,ron=.3):
    assert 'Rp screen upstream 105' in text
    return text.replace('Sp screen upstream bypass 0 BYPASS','').replace('Rp screen upstream 105',
        f'Bpilot screen upstream I=V(screen,upstream)/(105-(105-105*{ron}/(105+{ron}))*V(bypass))').replace('13.998004 50n 50n','13.998004 700n 700n').replace('Strack pbuf memoryp bypass 0 TRACK','Btrack pbuf memoryp I=V(pbuf,memoryp)*(1n+.01*V(bypass))')
