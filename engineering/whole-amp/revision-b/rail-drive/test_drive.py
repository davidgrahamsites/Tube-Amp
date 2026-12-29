"""Independent window, allocation and heat-tile checks. No active circuit runs."""
from pathlib import Path
import sys
import gc
import unittest
import numpy as np
from reference import rd,compact
from ledger import calm
from integrate import integrate

WORK=Path(sys.argv[1])
sys.argv=sys.argv[:1]
HERE=Path(__file__).resolve().parent


class Bound(unittest.TestCase):
    def test_idle_ramp(self):
        for stress in (True,False):
            for khz in (376,400,424):
                matrix,rs,rl=calm(khz,stress,15.75)
                leg=rd.first.ex.ripple.Leg(6.5e-6,680e-9,rl,rs)
                check=rd.first.ex.exact.response(leg,khz*1000,15.75,4e-9)
                self.assertLess(abs(np.sqrt(matrix[0,0])-check["leg_rms_A"]),1.e-7)
                self.assertLess(abs(15.75*matrix[5,6]-2*check["leg_rms_A"]**2*(rs+rl)),2.e-7)

    def test_drives(self):
        reader=compact(True)
        direct=list(rd.scenarios(True))
        self.assertTrue(direct)
        for endpoint,k,drive in direct:
            pulse=rd.read(rd.direct_path(endpoint,k,drive))
            m=np.asarray(pulse["second"])
            on=rd.record(WORK,reader,drive=drive,endpoint=endpoint,khz=k).detail
            self.assertNotIn("active_15V_A",on)
            self.assertEqual(on["trace"],pulse["trace"])
            self.assertAlmostEqual(on["U1_A"],pulse["reading"]["watts"]["filter_A"]-15.75/44000+.00038,12)
            self.assertAlmostEqual(on["idle_envelope_W"],15.75*.01975,12)
            self.assertAlmostEqual(on["remaining_idle_W"]+sum(on["idle_switch_and_LC_W"].values())+
                                   on["idle_AC_copper_W"],15.75*.01975,12)
            self.assertAlmostEqual(on["added_AVCC_W"],.063,12)
            self.assertAlmostEqual(on["additional_unknown_W"],.2,12)
            for a in (0,1):
                self.assertAlmostEqual(m[a,a]*on["choke_ohm"]+.05,on["parts_W"]["L"+str(1+a)],12)
                self.assertAlmostEqual(m[3+a,3+a]*.03,on["parts_W"]["C"+str(17+a)],12)
            self.assertAlmostEqual(on["parts_W"]["U2"],on["remaining_idle_W"]+on["U2_pin_W"]+.163+
                                   on["switch_ohm"]*(m[0,0]+m[1,1]),12)
            self.assertAlmostEqual(on["active_rail_A"]*15.75+on["import_W"],
                                   on["off_board_and_storage_W"]+on["total_board_W"],10)
            self.assertAlmostEqual(m[5,6]*15.75,pulse["reading"]["watts"]["output_W"],9)
            np.testing.assert_allclose(m[0]-m[2],m[3],atol=1.e-11)
            np.testing.assert_allclose(m[1]+m[2],m[4],atol=1.e-11)
            for name in ("B","equal"):
                stress=rd.record(WORK,reader,drive=drive,endpoint=endpoint,khz=k,controls=name,contact="stress").detail
                high=rd.record(WORK,reader,drive=drive,endpoint=endpoint,khz=k,controls=name).detail
                self.assertEqual(high["contacts_W"],0.)
                self.assertGreater(stress["contacts_W"],0.)
                for ref,r in zip(("R10","R13"),high["control_nominal_ohm"][:2]):
                    self.assertAlmostEqual(high["parts_W"][ref],15.75**2/(.99*r),12)
                    self.assertLess(stress["parts_W"][ref],high["parts_W"][ref])

    def test_scaled_separate(self):
        ratio=1.05
        for endpoint in rd.CASES:
            for k in (376,400,424):
                p=rd.drive_case(WORK,endpoint,k,"reference")
                q=rd.drive_case(WORK,endpoint,k,"scaled")
                self.assertEqual(q.kind,"scaled")
                self.assertEqual(q.trace,p.trace)
                np.testing.assert_allclose(q.gram[:6,:6],ratio**2*p.gram[:6,:6],atol=1.e-11)
                self.assertAlmostEqual(q.delivered,p.delivered*ratio**2,12)
        with self.assertRaises(ValueError):rd.drive_case(WORK,"idle",424,"increased")
        with self.assertRaises(ValueError):rd.drive_case(WORK,"bound-low",444,"fixed")
        with self.assertRaises(ValueError):rd.drive_case(WORK,"bound-low",424,"guess")

    def test_tiles(self):
        for thin in (True,False):
            reader=rd.open_reader(WORK,thin)
            for endpoint,k,name in rd.scenarios(True):
                for option in rd.NAMES:
                    item=rd.record(WORK,reader,drive=name,endpoint=endpoint,khz=k,controls=option)
                    tile=item.tiles(reader)
                    self.assertGreater(len(tile),0)
                    self.assertAlmostEqual(tile[:,4].sum(),item.detail["copper_W"],9)
                    self.assertGreater(tile[:,4].min(),0.)
                    del tile
            del reader
            gc.collect()


if __name__=="__main__":
    unittest.main()
