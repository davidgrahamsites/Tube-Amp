import AppKit
import SwiftUI
@main struct Preview {
    @MainActor static func main() throws {
        _ = NSApplication.shared
        let dir = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory:true)
        let book = BenchNotebook(store: BenchStore(file:dir.appending(path:"testpreview.json")))
        let idle = LiveFeed()
        var r = BenchRun()
        r.sample = "EXAMPLE"
        r.identified = true
        r.p1 = "171"
        r.p2 = "172"
        r.cap = "2.7 nF ±5% film, 100 V"
        r.pair = "50.0"
        r.instrument = "Example"
        r.setupChecked = true
        r.loadChecked = true
        r.bounds = ["p1":"0.6","p2":"0.5","load":"0.01"]
        for step in [BenchStep.windings,.load,.before,.review] {
            if step == .load { r.bounds?["p2"] = "0.3" }
            if step == .review {
                for v in BenchRun.levels {
                    r.values[v.key] = v == .output ? "1.58" : "100"
                    r.bounds?[v.key] = v == .output ? "0.01" : "0.5"
                }
                r.clean = true
            }
            book.step = step
            book.run = r
            let panel = NSHostingView(rootView: BenchPanel(book: book, feed:idle).frame(width:355,height:800).background(Color.white).environment(\.colorScheme,.light))
            panel.setFrameSize(NSSize(width:355,height:800))
            panel.layoutSubtreeIfNeeded()
            let data = panel.bitmapImageRepForCachingDisplay(in:panel.bounds)!
            panel.cacheDisplay(in:panel.bounds,to:data)
            try data.representation(using:.png, properties:[:])!.write(to:dir.appending(path:"t05-"+step.key+".png"))
        }
    }
}
