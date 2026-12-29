"""Assemble the Main study. Sheet modules cannot change the electrical contract."""
from drafting import build
from library_links import attach
from main_contract import circuit
import main_input as a
import main_loop as b
import main_output as d


def draw(folder,target):
    chapters=[
        ('01_channels','Channel selection',a.select,'Trace K1, K2 and their discharge paths.'),
        ('02_clean','Clean stages',a.clean,'Check the V1 grid, plate and cathode leads.'),
        ('03_clean_tone','Clean tone controls',lambda s:a.tones(s,True),'Keep both branches behind C120 and C121.'),
        ('04_drive_gain','Drive gain',a.gain,'Trace RV4 between C131 and the V2 grid network.'),
        ('05_drive','Drive stages',a.drive,'Check V2, V3 and the follower output.'),
        ('06_drive_tone','Drive tone controls',lambda s:a.tones(s,False),'Trace the split block before the drive tone network.'),
        ('07_raw','Channel outputs',b.clean_out,'Keep JM031 and JM044 off the pedal jacks.'),
        ('08_buffers','Attenuators and buffers',b.dividers,'Check both buffered paths to the K2 contacts.'),
        ('09_jacks','Pedal jacks',b.jacks,'Test the RETURN normal through JM902.'),
        ('10_trim','Return gain',b.gain,'Set RV901 for the loaded 20 dB bridge.'),
        ('11_link','Filter and Reverb ports',b.external,'Check both module boundaries before connecting.'),
        ('12_rails','Supply and bypass',b.supply,'Trace the three conductors on JM903.'),
        ('13_phase','Phase inverter',d.inverter,'Follow MIX_OUT and the feedback return.'),
        ('14_grids','Output grid feeds',d.grids,'Check bias continuity on both grid feeds.'),
        ('15_feedback','Output feedback',d.feedback,'Use OT_4 at every selector position.'),
        ('16_mounts','Mechanical support',d.mounts,'Check all mounting hardware with power off.')]
    c=circuit(folder)
    notes=['Development circuit only. Do not order, build or power. The old board is incompatible.',
           'External sockets, controls and test fixtures have separate checks. The PA340 path is retired.',
           'Keep PCB layout on hold. Check the package list and the electrical limits before use.']
    source,pages=build(target,'Main_B','Main   /   Development',c.parts,[r[:3] for r in chapters],notes,
          descriptions=[r[-1] for r in chapters])
    attach(source.parent)
    return source,pages
