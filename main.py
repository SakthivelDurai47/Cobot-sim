# SME Cobot Feasibility Simulator — Application entry point.

import sys
from PyQt6.QtWidgets import QApplication
from gui import MainWindow
from robot import Robot

# Set to True to run Part 2 visual diagnostic (cycle targets every 1 s).
TEST_MODE = False


def main() -> None:
    # Optionally run console diagnostics (removed test files during workspace cleanup)
    # Diagnostics can be run via separate scripts if needed.

    app = QApplication(sys.argv)
    # apply a cohesive dark/futuristic style sheet and other global UI tweaks
    try:
        # ui_utils may not be available in tests, guard import
        from ui_utils import apply_global_style
        apply_global_style(app)
    except ImportError:
        pass
    # allow optional override of DOF via environment variable for experimentation
    import os
    dof_count = int(os.getenv("ROBOT_DOF", "2"))
    # create robot instance with requested DOF, then hand to MainWindow
    robot = None
    if dof_count != 2:
        # use same default geometry as non-test mode
        robot = Robot(
            dof_count=dof_count,
            link_lengths=[150.0] * dof_count,
            base_x=0.0,
            base_y=0.0,
            max_angular_speed=2.0,
        )
    window = MainWindow(test_mode=TEST_MODE, robot=robot)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
