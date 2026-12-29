"""Compose PowerControl B and keep all component changes independent of the graphic pages."""
from pc_base import original,controls
from pc_aux import supply
from pc_u5 import breaker,logic,detector
from pc_high import high,bias,heater


from pc_parts import select


def circuit(folder):
    c=original(folder)
    for section in (controls,supply,breaker,logic,detector,high,bias,heater):
        section(c)
    select(c)
    return c
