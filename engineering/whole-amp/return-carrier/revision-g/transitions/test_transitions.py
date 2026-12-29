"""Independent numerical checks of the desk equations and retained failures."""
import alternatives
import unittest

import hold
import inputs
import led_cases
import limits
import study
import supply


class Transitions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x=inputs.get()
        cls.summary,cls.records=study.deck()

    def test_earlier_cases(self):
        self.assertEqual(self.summary["replayed_windows"],216)
        self.assertEqual(self.summary["charge_crosschecks"],12)
        self.assertEqual(len(self.records["cold"]),3072)
        self.assertEqual(len(self.records["led"]),20)
        self.assertAlmostEqual(self.summary["budget_mA"],98.60042115699674)

    def test_va_independent_midpoint(self):
        # Independent integration of the positive-only diode path.
        for ramp in (0.,.1,1.):
            r,c,diode,i=335.993333333,.00060048,1.25,.005354692789969
            va,_,_=supply.va_profile(14.5,ramp,c,r,diode,i)
            dv=lambda t,y:(max(0.,14.5*(min(1,t/ramp) if ramp else 1)-diode-y)/r-i)/c
            step=.00005
            y=0.
            for k in range(1,32001):
                t=(k-1)*step
                mid=max(0,y+dv(t,y)*step/2)
                y=max(0,y+dv(t+step/2,mid)*step)
                if k in (100,1000,2000,5000,15000,32000):
                    self.assertAlmostEqual(y,va(step*k),delta=3e-6)

    def test_charge_and_energy(self):
        for row in self.records["cold"]:
            if row["rise_ms"]==0:
                final=row["J2_V"]-(.03 if row["face"]=="peak" else .25)
                # Energy from source less final energy on the capacitor.
                expected=1.594*final*(row["J2_V"]-.5*final)
                self.assertAlmostEqual(row["U5_cap_energy_mJ"],expected,places=8)
                self.assertIsNone(row["J2_peak_mA"])
            else:
                self.assertLessEqual(row["J2_aligned_mA"],row["J2_peak_mA"]+1e-9)
        for version in ("single","dual"):
            s=self.summary["cold"][version]
            self.assertEqual(s["no_solution"]["V3_60_ms"],1344)
            self.assertEqual(s["no_solution"]["V3_75_ms"],0)
        self.assertGreater(self.summary["cold"]["dual"]["maxima"]["J2_peak_mA"],self.summary["budget_mA"])
        self.assertLess(self.summary["cold"]["dual"]["maxima"]["J2_aligned_mA"],self.summary["budget_mA"])

    def test_voltage_limits(self):
        new=self.summary["dividers"]["dual"]
        self.assertGreater(new["pin_at_fall"][0],.5)
        self.assertLess(self.summary["dividers"]["intermediate"]["pin_at_fall"][0],.5)
        self.assertGreater(new["return_low"][0],15.75)
        self.assertLess(new["ENA_high"][1],10.)
        # Derive the tap voltage directly with a one-sided current sink.
        self.assertAlmostEqual(new["pin_at_EN"][0],1.183*.99/2-1e-7*33000*.99*1.01/2)
        self.assertGreater(self.summary["control"]["cases"][0]["margin_at_0V1_mV"],0.)
        self.assertLess(self.summary["control"]["cases"][0]["margin_at_0V4_mV"],0.)

    def test_led_cases(self):
        LED=self.summary["LED"]
        self.assertLess(LED["failed"]["Imin_mA"],5.)
        self.assertGreater(LED["proposed"]["Imin_mA"],5.15)
        self.assertGreater(LED["proposed"]["margin_mV"],190.)
        self.assertLess(LED["faults"]["one_output_open_mA"],5.)
        self.assertLess(LED["faults"]["one_limiter_open_margin_V"],0)
        self.assertLess(LED["faults"]["source_bypass_short_mA"],30.)
        self.assertGreater(LED["faults"]["double_fault_mA"],30.)

    def test_fall_and_recharge(self):
        rows=self.records["loss"]
        sample=next(i for i in rows if i["led"]=="four" and i["bank"]==4 and i["retained"]==.6
                    and i["extra_us"]==0 and i["step_V"]==.15)
        self.assertTrue(sample["passed"])
        for t in (100,300,600):
            self.assertAlmostEqual((sample["VP_start_V"]-sample["V"+str(t)])*792,t*sample["total_A"])
        self.assertEqual(self.records["refill"][0]["first_failed_hit"],2)
        self.assertTrue(any(row["above_typ_fast_trip"] for row in self.records["reclose"]))
        self.assertTrue(any(row["failed_hit"] is None for row in self.records["analog"]))

    def test_upstream_divider_all_rows(self):
        for row in self.records["limits"]:
            old,=[v for v in self.x["steady"]["cases"] if v["j2_V"]==row["J2_V"] and
                  v["total_drop_V"]==row["drop_V"] and v["right_on"]==row["right_on"]]
            delta_up=row["J2_mA"]-old["J2_mA"]
            delta_load=row["VP_mA"]-old["VP_mA"]
            self.assertAlmostEqual(delta_up-delta_load,row["RAW_divider_increment_uA"]/1000,places=10)
            self.assertAlmostEqual(row["path_mW"],row["VP_mA"]*row["drop_V"],places=10)
            self.assertGreater(delta_up,delta_load)
            if row["led"]=="original" and row["hot_factor"]==1.:
                self.assertEqual(old["VP_mA"],row["VP_mA"])
                self.assertAlmostEqual(old["path_loss_mW"],row["path_mW"])

    def test_e96_bounds(self):
        data=self.summary["alternatives"]
        for item in data["Rset_windows"]:
            lo,hi=item["nominal_ohm"]
            ro,t=item["Rout_ohm"],item["tolerance"]
            n=4 if ro==66.75 else 1
            self.assertAlmostEqual(alternatives.grade(lo,ro,t,t,n)["IF_min_mA"],5.)
            self.assertAlmostEqual(alternatives.grade(hi,ro,t,t,n)["margin_mV"],0.)
            self.assertIn(38300,item["E96"])
            self.assertFalse(alternatives.grade(lo-1,ro,t,t,n)["pass_current"])
            self.assertFalse(alternatives.grade(hi+1,ro,t,t,n)["pass_voltage"])
        for item in self.records["drift"]:
            self.assertTrue(item["pass_current"] and item["pass_voltage"])
        self.assertEqual(len(self.records["e96"]),42)

    def test_charging_resistors(self):
        data=self.summary["alternatives"]["VA"]
        self.assertLess(data["healthy_peak_mW"],250.)
        self.assertGreater(data["shorted_mate_peak_mW"],500.)
        self.assertEqual([r["VA_can_start"] for r in data["failure"]],[True,False,False])
        self.assertAlmostEqual(data["healthy_peak_mW"]*4,data["shorted_mate_peak_mW"])

    def test_static(self):
        old,new=self.summary["active_leakage"]
        self.assertAlmostEqual(old["spare_uA"],10.194623149686322)
        self.assertGreater(new["spare_uA"],160.)
        self.assertGreater(max(i["VP_uA"] for i in self.records["stopped"]),3000)
        self.assertFalse(self.summary["VA_hot"][-1]["clear_success"])
        self.assertTrue(all(i["margin_39_mA"]>0 for i in self.summary["static"]))
        self.assertFalse(self.summary["hardware_verified"] or self.summary["release"])


if __name__=="__main__":
    unittest.main()
