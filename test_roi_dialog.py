import unittest
from PyQt6.QtWidgets import QApplication
from roi_dialog import ROIConfigDialog
from roi_engine import ROIEngine

class RoiDialogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication([])

    def test_create_dialog(self):
        dlg = ROIConfigDialog(ROIEngine())
        # ensure layout populated and no crash
        self.assertIsNotNone(dlg)
        self.assertEqual(dlg.windowTitle(), "ROI Configuration & Analysis")

if __name__ == '__main__':
    unittest.main()
