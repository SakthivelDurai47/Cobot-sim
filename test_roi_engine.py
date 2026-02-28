import unittest

from roi_engine import ROIEngine, AssumptionSet


class ROITest(unittest.TestCase):
    def test_dof_cost_scaling(self):
        # verify purchase price scales with DOF using default markup
        base = AssumptionSet(robot_dof=2)
        engine_base = ROIEngine(base)
        scaled_base = engine_base.get_scaled_robot_purchase_price()
        self.assertAlmostEqual(scaled_base, base.robot_purchase_price)

        high = AssumptionSet(robot_dof=6)
        engine_high = ROIEngine(high)
        scaled_high = engine_high.get_scaled_robot_purchase_price()
        expected = base.robot_purchase_price * (1 + base.dof_cost_markup_per_extra * (6 - 2))
        self.assertAlmostEqual(scaled_high, expected)

    def test_roi_changes_with_dof(self):
        # ROI metrics should reflect higher upfront cost for higher DOF
        low = AssumptionSet(robot_dof=2)
        hi = AssumptionSet(robot_dof=6)
        engine_low = ROIEngine(low)
        engine_hi = ROIEngine(hi)
        res_low = engine_low.run_full_analysis()
        res_hi = engine_hi.run_full_analysis()
        # scaled price increases so payback should worsen (higher months)
        self.assertGreater(res_hi.payback_months, res_low.payback_months)
        # ROI percentage should drop when DOF increases
        self.assertLess(res_hi.five_year_roi_percentage, res_low.five_year_roi_percentage)


if __name__ == "__main__":
    unittest.main()
