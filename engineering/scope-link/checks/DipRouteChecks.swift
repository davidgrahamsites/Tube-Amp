#if DIP_ROUTE_CHECK
@main enum DipRouteChecks {
    static func main() {
        let cases: [(String, UInt8, UInt8)] = [("",1,1),("-ch2",2,1),("-input2",1,2),("-both2",2,2)]
        for (suffix, output, input) in cases {
            for action in ["--measure", "--check"] {
                let route = DipRoute(action + suffix)
                precondition(route?.measure == (action == "--measure"))
                precondition(route?.source == output && route?.input == input)
            }
        }
        for invalid in ["--measure-ch2-input2","--check-both","--measure-both2-extra","--start",""] {
            precondition(DipRoute(invalid) == nil)
        }
        print("PASS four signal paths for check and measure. Five invalid choices rejected.")
    }
}
#endif
