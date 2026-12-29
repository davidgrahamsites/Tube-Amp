"""Create one review candidate; never overwrite active PCB or project rules."""
from pathlib import Path
import json,sys,shutil,hashlib,math
import pcbnew as p
ROOT=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=False)
src=ROOT/'boards/Renegade_Reverb.kicad_pcb';dst=out/src.name
for ext in ['.kicad_pro','.kicad_dru']:
 f=src.with_suffix(ext)
 if f.exists():shutil.copy2(f,out/f.name)
b=p.LoadBoard(str(src));g=b.FindNet('GND');assert g and not list(b.Zones())
mm=p.FromMM
# The full artwork is copper-clear on F.Cu only; B.Cu remains under the letters.
def polygon(z,pts,hole=-1):
 poly=z.Outline()
 if hole<0:poly.NewOutline()
 else:poly.NewHole()
 for x,y in pts:poly.Append(mm(x),mm(y),-1,hole)
def keepout(name,layer,outer,holes=()):
 z=p.ZONE(b);z.SetLayer(layer);z.SetIsRuleArea(True);z.SetZoneName(name)
 z.SetDoNotAllowTracks(True);z.SetDoNotAllowVias(True);z.SetDoNotAllowPads(True);z.SetDoNotAllowZoneFills(True);z.SetDoNotAllowFootprints(False)
 polygon(z,outer)
 for i,q in enumerate(holes):polygon(z,q,i)
 b.Add(z);return z
for layer in [p.F_Cu,p.B_Cu]:
 z=p.ZONE(b);z.SetLayer(layer);z.SetNetCode(g.GetNetCode());z.SetZoneName('GND return copper - engineering candidate')
 z.SetLocalClearance(mm(.5));z.SetMinThickness(mm(.25));z.SetPadConnection(p.ZONE_CONNECTION_THERMAL)
 z.SetThermalReliefGap(mm(.5));z.SetThermalReliefSpokeWidth(mm(.5));z.SetIslandRemovalMode(p.ISLAND_REMOVAL_MODE_ALWAYS)
 polygon(z,[(1,1),(159,1),(159,99),(1,99)]);b.Add(z)
 # Provisional 9mm diameter metal-fastener exclusion. Final washer fit remains open.
 for x,y in [(5,5),(155,5),(5,95),(155,95)]:
  keepout('Mounting fastener keepout',layer,[(x+4.5*math.cos(i*math.pi/8),y+4.5*math.sin(i*math.pi/8)) for i in range(16)])
a=json.loads((ROOT/'lettering-geometry.json').read_text());ox,oy=a['placement_mm'];qs=[[(x+ox,y+oy) for x,y in q] for q in a['loops_mm']]
keepout('GoodGaryAmps - approved negative copper lettering',p.F_Cu,qs[0],qs[1:])
# Six letter counters are grounded to the uninterrupted opposite-layer copper.
centres=[]
for q in qs[1:]:centres.append(((min(x for x,y in q)+max(x for x,y in q))/2,(min(y for x,y in q)+max(y for x,y in q))/2))
# Peripheral stitching has no trace/pad displacement; DRC must confirm clearance.
centres += [(20,4),(40,4),(112,4),(20,96),(75,96),(125,96)]
for x,y in centres:
 v=p.PCB_VIA(b);v.SetPosition(p.VECTOR2I(mm(x),mm(y)));v.SetWidth(mm(.6));v.SetDrill(mm(.3));v.SetViaType(p.VIATYPE_THROUGH);v.SetLayerPair(p.F_Cu,p.B_Cu);v.SetNetCode(g.GetNetCode());b.Add(v)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(dst),b)
# Readback verifies native parsing and fill, not noise/thermal performance.
c=p.LoadBoard(str(dst));zones=[z for z in c.Zones() if not z.GetIsRuleArea()]
report={'active_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'candidate_sha256':hashlib.sha256(dst.read_bytes()).hexdigest(),'tool':p.GetBuildVersion(),'artwork_size_mm':[a['width_mm'],a['height_mm']],'placement_mm':[ox,oy],'added_ground_vias':centres,'zones':[{'layer':c.GetLayerName(z.GetLayer()),'net':z.GetNetname(),'filled':z.IsFilled(),'polygon_count':z.GetFilledPolysList(z.GetLayer()).OutlineCount()} for z in zones],'adopted':False,'limits':'Ground/PE reconciliation and whole assembly return-current/thermal/EMC validation remain open.'}
(out/'candidate.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
