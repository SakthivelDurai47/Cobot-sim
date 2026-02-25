import unittest
from PyQt6.QtWidgets import QApplication
from gui import MainWindow
from robot import Robot
import numpy as np

class GuiLayoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # create one QApplication for all tests
        cls.app = QApplication([])

    def setUp(self):
        self.win = MainWindow(test_mode=True)
        # show window so that widget visibility properties are accurate
        self.win.show()
        # process events to ensure layout is applied
        QApplication.processEvents()

    def test_roi_toggle_changes_visibility(self):
        # initially ROI labels should be hidden
        self.assertFalse(self.win._roi_visible)
        self.assertFalse(self.win._annual_manual_cost_label.isVisible())
        # toggle on
        self.win._on_toggle_roi()
        self.assertTrue(self.win._roi_visible)
        self.assertTrue(self.win._annual_manual_cost_label.isVisible())
        # toggle off
        self.win._on_toggle_roi()
        self.assertFalse(self.win._roi_visible)
        self.assertFalse(self.win._annual_manual_cost_label.isVisible())

    def test_panel_and_view_minimums(self):
        # control panel should have size constraints
        # retrieve the scroll area we wrapped around the control panel
        scroll = self.win._control_scroll
        self.assertGreaterEqual(scroll.minimumWidth(), 200)
        self.assertLessEqual(scroll.maximumWidth(), 350)
        # view should have minimum width set (unchanged by showing)
        self.assertGreaterEqual(self.win._view.minimumWidth(), 400)

    def test_set_robot_target_handles_multi_dof(self):
        """Click/target logic should work when robot has more than two axes."""
        # create a separate MainWindow with a 3-DOF robot passed in
        r3 = Robot(dof_count=3, link_lengths=[100.0, 100.0, 100.0])
        win3 = MainWindow(test_mode=True, robot=r3)
        win3.show()
        QApplication.processEvents()

        # call the helper that would be invoked on mouse click
        win3.set_robot_target(150, 150)
        self.assertEqual(len(r3.target_joint_angles), 3)
        # angles should no longer all be zero after IK computation
        self.assertTrue(np.any(r3.target_joint_angles != 0.0))

        # make sure visual test tick also handles the array result
        win3._visual_test_index = 0
        win3._on_visual_test_tick()
        self.assertEqual(len(r3.target_joint_angles), 3)

if __name__ == '__main__':
    unittest.main()
