"""Transfer a chosen copper plan to native KiCad tracks and through vias."""
import pcbnew as k
from assemble import mm,stamp


def add(board,tag,nets,solution):
    n=board.GetCopperLayerCount()
    layers=[k.F_Cu]+[getattr(k,'In'+str(i)+'_Cu') for i in range(1,n-1)]+[k.B_Cu]
    for i,(name,lay,x,y,u,v,width) in enumerate(solution['tracks']):
        assert name in nets and 0<=lay<n and width>=.3
        assert (x,y)!=(u,v) and (x==u or y==v or abs(abs(x-u)-abs(y-v))<1.e-5)
        track=k.PCB_TRACK(board)
        track.SetLayer(layers[lay])
        track.SetWidth(k.FromMM(width))
        track.SetStart(mm((x,y)))
        track.SetEnd(mm((u,v)))
        track.SetNet(nets[name])
        track.SetUuid(stamp(tag+'/track/'+str(i)))
        board.Add(track)
    for i,(name,x,y,diameter,drill) in enumerate(solution['vias']):
        via=k.PCB_VIA(board)
        via.SetViaType(k.VIATYPE_THROUGH)
        via.SetLayerPair(k.F_Cu,k.B_Cu)
        via.SetWidth(k.FromMM(diameter))
        via.SetDrill(k.FromMM(drill))
        via.SetPosition(mm((x,y)))
        via.SetNet(nets[name])
        via.SetUuid(stamp(tag+'/via/'+str(i)))
        board.Add(via)
    board.BuildConnectivity()
