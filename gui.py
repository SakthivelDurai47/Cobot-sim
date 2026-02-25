# GUI layer: Main window, scene, view, grid, draggable items.

import math
from PyQt6.QtWidgets import (
    QMainWindow,
    QGraphicsView,
    QGraphicsScene,
    QGraphicsRectItem,
    QGraphicsEllipseItem,
    QGraphicsSimpleTextItem,
    QGraphicsLineItem,
    QGraphicsItem,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QInputDialog,
    QGraphicsPathItem,
    QDialog,
    QSpinBox,
    QDoubleSpinBox,
    QGridLayout,
    QComboBox,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QScrollArea,
    QSplitter,
)
from PyQt6.QtCore import Qt, QRectF, QTimer
from PyQt6.QtGui import QPainter, QPen, QColor, QBrush, QTransform, QPainterPath
import numpy as np

from robot import Robot
from safety import SafetyManager
from safety import SAFETY_NORMAL, SAFETY_REDUCED, SAFETY_STOP, SAFETY_COLLISION
from safety import OUTER_ZONE_RADIUS, INNER_ZONE_RADIUS, WARNING_ZONE_RADIUS, STOP_ZONE_RADIUS
from analytics import SessionAnalytics, HUMAN_HOURLY_WAGE, ROBOT_OPERATIONAL_COST, cost_per_part, FinancialModel
from worker import ManualWorker
from task import Task, TaskEngine, TASK_TEMPLATES, Waypoint
from roi_engine import ROIEngine, AssumptionSet
from roi_report import ROIReportGenerator
from roi_dialog import ROIConfigDialog

# Safety zone radii (mm) for visualization — now imported from safety module for consistency
ZONE_GREEN_RADIUS = OUTER_ZONE_RADIUS      # Normal safe zone
ZONE_YELLOW_RADIUS = WARNING_ZONE_RADIUS    # Warning (outer)
ZONE_RED_RADIUS = STOP_ZONE_RADIUS          # Stop zone (inner)

# Part 2 visual diagnostic: targets cycled every 1 second when test mode is on
VISUAL_TEST_TARGETS = [(500, 0), (0, 500), (-500, 0), (0, -500), (400, 400)]
VISUAL_TEST_INTERVAL_MS = 1000

# Simulation loop: ~60 FPS
SIMULATION_INTERVAL_MS = 16
SIMULATION_DT = 0.016

# Demo Pick-and-Place mission: A = Pick, B = Place
MISSION_POINT_A = (-400.0, 200.0)
MISSION_POINT_B = (400.0, 200.0)

GRID_STEP = 50
SCENE_SIZE = 2000
SCENE_HALF = SCENE_SIZE // 2


class FactoryScene(QGraphicsScene):
    """2D top-down workspace. sceneRect centered at (0,0), 2000x2000. Supports drag-drop."""

    def __init__(self, parent=None, robot=None):
        super().__init__(
            -SCENE_HALF, -SCENE_HALF,
            SCENE_SIZE, SCENE_SIZE,
            parent=parent,
        )
        self._robot = robot
        self._on_element_dropped = None  # Callback when element is dropped

    def set_robot(self, robot) -> None:
        """Set the robot used for click-to-target (IK)."""
        self._robot = robot

    def set_element_dropped_callback(self, callback: callable) -> None:
        """Register callback for when element is dropped. Callback(element_type, x, y)."""
        self._on_element_dropped = callback

    def handle_palette_drop(self, element_type: str, x: float, y: float) -> None:
        """Public helper for views to forward drops from the layout palette."""
        if callable(self._on_element_dropped):
            self._on_element_dropped(element_type, x, y)

    def mousePressEvent(self, event):
        # When scene gets the event, no item accepted it (e.g. click on safety zones or empty grid)
        if event.button() == Qt.MouseButton.LeftButton and self._robot is not None:
            pos = event.scenePos()
            x, y = pos.x(), pos.y()
            result = self._robot.calculate_ik(x, y)
            # result is tuple for 2‑DOF, ndarray for 3+ DOF
            if isinstance(result, tuple):
                theta1, theta2 = result
                self._robot.target_theta1 = theta1
                self._robot.target_theta2 = theta2
            else:
                self._robot.target_joint_angles = result
        super().mousePressEvent(event)

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        super().drawBackground(painter, rect)
        pen = QPen(QColor(220, 220, 220), 1)
        painter.setPen(pen)
        left = int(rect.left()) // GRID_STEP * GRID_STEP
        right = int(rect.right()) // GRID_STEP * GRID_STEP + GRID_STEP
        top = int(rect.top()) // GRID_STEP * GRID_STEP
        bottom = int(rect.bottom()) // GRID_STEP * GRID_STEP + GRID_STEP
        x = left
        while x <= right:
            painter.drawLine(int(x), int(rect.top()), int(x), int(rect.bottom()))
            x += GRID_STEP
        y = top
        while y <= bottom:
            painter.drawLine(int(rect.left()), int(y), int(rect.right()), int(y))
            y += GRID_STEP


class DraggableItem(QGraphicsRectItem):
    """Rectangle item that can be dragged."""

    def __init__(self, x: float, y: float, w: float, h: float, parent=None, on_double_click: callable | None = None):
        super().__init__(0, 0, w, h, parent=parent)
        self.setPos(x, y)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self._drag_start = None
        self._on_double_click = on_double_click

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = self.pos() - self.mapToScene(event.pos())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_start is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.setPos(self.mapToScene(event.pos()) + self._drag_start)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        # Open a resize dialog via callback if provided
        if callable(self._on_double_click):
            self._on_double_click(self)
        super().mouseDoubleClickEvent(event)


class DraggableCircleItem(QGraphicsEllipseItem):
    """Circle item that can be dragged. Same drag behavior as DraggableItem."""

    def __init__(self, x: float, y: float, diameter: float, parent=None, on_double_click: callable | None = None):
        super().__init__(0, 0, diameter, diameter, parent=parent)
        self.setPos(x, y)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self._drag_start = None
        self._on_double_click = on_double_click

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = self.pos() - self.mapToScene(event.pos())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_start is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.setPos(self.mapToScene(event.pos()) + self._drag_start)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if callable(self._on_double_click):
            self._on_double_click(self)
        super().mouseDoubleClickEvent(event)


class FactoryView(QGraphicsView):
    """Graphics view that accepts drag-and-drop from the layout palette."""

    def __init__(self, scene: QGraphicsScene, parent=None):
        super().__init__(scene, parent)
        # Enable drag-and-drop on the viewport so QDragManager has a valid target.
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasText():
            element_type = event.mimeData().text()
            # Map drop position into scene coordinates
            pos = self.mapToScene(event.position().toPoint())
            scene = self.scene()
            if isinstance(scene, FactoryScene):
                scene.handle_palette_drop(element_type, pos.x(), pos.y())
            event.acceptProposedAction()
        else:
            super().dropEvent(event)


class HumanProxy(DraggableCircleItem):
    """Orange draggable circle representing human position for safety monitoring."""

    def __init__(self, x: float, y: float, diameter: float = 50, parent=None):
        super().__init__(x - diameter / 2, y - diameter / 2, diameter, parent=parent)
        self.setBrush(QBrush(QColor(255, 165, 0)))
        self.setPen(QPen(QColor(200, 130, 0), 2))


# Z-ordering: grid is drawBackground; zones low, draggables high
Z_VALUE_ZONES = -10
Z_VALUE_DRAGGABLES = 10


def setup_scene(scene: FactoryScene) -> None:
    """Add Machine (Z already set). Robot Base is created and added by MainWindow."""
    machine = DraggableItem(100, 50, 120, 80)
    machine.setBrush(QBrush(QColor(70, 130, 180)))
    machine.setPen(QPen(QColor(50, 100, 150)))
    machine.setZValue(Z_VALUE_DRAGGABLES)
    lbl = QGraphicsSimpleTextItem("Machine", machine)
    lbl.setPos(60 - lbl.boundingRect().width() / 2, 40 - lbl.boundingRect().height() / 2)
    scene.addItem(machine)
    return machine


def create_robot_base_item(center_x: float, center_y: float, radius: float = 40) -> DraggableCircleItem:
    """Robot base circle with local (0,0) at center so arm children use local coords."""
    # DraggableCircleItem(center_x, center_y, diameter): we want ellipse centered at origin in local coords
    item = DraggableCircleItem(center_x, center_y, 2 * radius)
    item.setBrush(QBrush(QColor(128, 128, 128)))
    item.setPen(QPen(QColor(80, 80, 80)))
    item.setZValue(Z_VALUE_DRAGGABLES)
    # Ellipse rect so center is at item origin for child arm coords
    item.setRect(-radius, -radius, 2 * radius, 2 * radius)
    lbl = QGraphicsSimpleTextItem("Robot Base", item)
    lbl.setPos(-lbl.boundingRect().width() / 2, -lbl.boundingRect().height() / 2)
    return item


def create_reach_circle(parent: QGraphicsItem, radius: float) -> QGraphicsEllipseItem:
    """Create a reach-circle attached to parent (robot base)."""
    item = QGraphicsEllipseItem(-radius, -radius, 2 * radius, 2 * radius)
    item.setBrush(QBrush(QColor(0, 120, 220, 30)))
    item.setPen(QPen(QColor(0, 120, 220, 150), 1, Qt.PenStyle.DashLine))
    item.setParentItem(parent)
    item.setZValue(Z_VALUE_ZONES - 1)
    item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
    return item


def create_worktable_item(x: float, y: float, w: float = 200, h: float = 80, on_double=None) -> DraggableItem:
    item = DraggableItem(x, y, w, h, on_double_click=on_double)
    item.setBrush(QBrush(QColor(200, 200, 220)))
    item.setPen(QPen(QColor(120, 120, 160), 2))
    lbl = QGraphicsSimpleTextItem("Worktable", item)
    lbl.setPos(w / 2 - lbl.boundingRect().width() / 2, h / 2 - lbl.boundingRect().height() / 2)
    item.setZValue(Z_VALUE_DRAGGABLES)
    return item


def create_conveyor_item(x: float, y: float, w: float = 300, h: float = 40, on_double=None) -> DraggableItem:
    item = DraggableItem(x, y, w, h, on_double_click=on_double)
    item.setBrush(QBrush(QColor(120, 80, 40)))
    item.setPen(QPen(QColor(80, 50, 20), 2))
    lbl = QGraphicsSimpleTextItem("Conveyor", item)
    lbl.setPos(w / 2 - lbl.boundingRect().width() / 2, h / 2 - lbl.boundingRect().height() / 2)
    item.setZValue(Z_VALUE_DRAGGABLES)
    return item


def create_cnc_item(x: float, y: float, w: float = 160, h: float = 120, on_double=None) -> DraggableItem:
    item = DraggableItem(x, y, w, h, on_double_click=on_double)
    item.setBrush(QBrush(QColor(70, 130, 180)))
    item.setPen(QPen(QColor(50, 100, 150), 2))
    lbl = QGraphicsSimpleTextItem("CNC", item)
    lbl.setPos(w / 2 - lbl.boundingRect().width() / 2, h / 2 - lbl.boundingRect().height() / 2)
    item.setZValue(Z_VALUE_DRAGGABLES)
    return item


class RobotConfigDialog(QDialog):
    """Configuration dialog for robot parameters: DOF, link lengths, joint limits, speed, payload."""

    def __init__(self, robot: Robot, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Robot Configuration")
        self.setGeometry(100, 100, 600, 500)
        self._robot = robot
        self._original_dof = robot.dof_count
        
        layout = QGridLayout(self)
        row = 0
        
        # DOF Selection
        layout.addWidget(QLabel("Degrees of Freedom:"), row, 0)
        self._dof_combo = QComboBox()
        self._dof_combo.addItems(["2-DOF", "3-DOF", "4-DOF", "5-DOF", "6-DOF"])
        self._dof_combo.setCurrentIndex(robot.dof_count - 2)
        layout.addWidget(self._dof_combo, row, 1)
        row += 1
        
        # Max Angular Speed
        layout.addWidget(QLabel("Max Angular Speed (rad/s):"), row, 0)
        self._speed_spinbox = QDoubleSpinBox()
        self._speed_spinbox.setRange(0.1, 10.0)
        self._speed_spinbox.setSingleStep(0.1)
        self._speed_spinbox.setValue(robot.max_angular_speed)
        layout.addWidget(self._speed_spinbox, row, 1)
        row += 1
        
        # Current Payload
        layout.addWidget(QLabel("Current Payload (kg):"), row, 0)
        self._payload_spinbox = QDoubleSpinBox()
        self._payload_spinbox.setRange(0.0, robot.max_payload_kg)
        self._payload_spinbox.setSingleStep(0.1)
        self._payload_spinbox.setValue(robot.payload_kg)
        layout.addWidget(self._payload_spinbox, row, 1)
        row += 1
        
        # Max Payload Capacity
        layout.addWidget(QLabel("Max Payload Capacity (kg):"), row, 0)
        self._max_payload_spinbox = QDoubleSpinBox()
        self._max_payload_spinbox.setRange(0.5, 50.0)
        self._max_payload_spinbox.setSingleStep(0.5)
        self._max_payload_spinbox.setValue(robot.max_payload_kg)
        layout.addWidget(self._max_payload_spinbox, row, 1)
        row += 1
        
        # Link Lengths (for variable DOF)
        layout.addWidget(QLabel("Link Lengths (mm):"), row, 0)
        row += 1
        self._link_spinboxes = []
        for i in range(6):
            hbox = QHBoxLayout()
            lbl = QLabel(f"Link {i + 1}:")
            spinbox = QDoubleSpinBox()
            spinbox.setRange(10.0, 500.0)
            spinbox.setSingleStep(5.0)
            if i < len(robot.link_lengths):
                spinbox.setValue(robot.link_lengths[i])
            hbox.addWidget(lbl)
            hbox.addWidget(spinbox)
            layout.addLayout(hbox, row, 0, 1, 2)
            self._link_spinboxes.append(spinbox)
            row += 1
            if i >= 2:  # Only show first 3 initially; adjust visibility based on DOF
                spinbox.setVisible(False)
        
        # Joint Limits Section
        layout.addWidget(QLabel("Joint Angle Limits (radians):"), row, 0)
        row += 1
        self._joint_limit_pairs = []
        for i in range(6):
            h_box = QHBoxLayout()
            lbl = QLabel(f"Joint {i + 1}:")
            min_spin = QDoubleSpinBox()
            min_spin.setRange(-np.pi, np.pi)
            min_spin.setSingleStep(0.1)
            max_spin = QDoubleSpinBox()
            max_spin.setRange(-np.pi, np.pi)
            max_spin.setSingleStep(0.1)
            
            if i < len(robot.joint_limits):
                min_val, max_val = robot.joint_limits[i]
                min_spin.setValue(min_val)
                max_spin.setValue(max_val)
            
            h_box.addWidget(lbl)
            h_box.addWidget(QLabel("Min:"))
            h_box.addWidget(min_spin)
            h_box.addWidget(QLabel("Max:"))
            h_box.addWidget(max_spin)
            layout.addLayout(h_box, row, 0, 1, 2)
            self._joint_limit_pairs.append((min_spin, max_spin))
            row += 1
            if i >= 2:
                min_spin.setVisible(False)
                max_spin.setVisible(False)
                lbl.setVisible(False)
        
        # Update visibility when DOF changes
        self._dof_combo.currentIndexChanged.connect(self._update_dof_visibility)
        
        # Buttons
        btn_layout = QHBoxLayout()
        apply_btn = QPushButton("Apply")
        cancel_btn = QPushButton("Cancel")
        apply_btn.clicked.connect(self._apply_changes)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(apply_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout, row, 0, 1, 2)
    
    def _update_dof_visibility(self):
        """Show/hide spinboxes based on selected DOF."""
        selected_dof = self._dof_combo.currentIndex() + 2
        for i in range(6):
            visible = i < selected_dof
            self._link_spinboxes[i].setVisible(visible)
            # Find labels and show/hide them too
            if i < len(self._joint_limit_pairs):
                # This is trickier; we'd need to track labels separately
                pass
    
    def _apply_changes(self):
        """Apply configuration to robot."""
        new_dof = self._dof_combo.currentIndex() + 2
        new_link_lengths = [self._link_spinboxes[i].value() for i in range(new_dof)]
        new_joint_limits = [
            (self._joint_limit_pairs[i][0].value(), self._joint_limit_pairs[i][1].value())
            for i in range(new_dof)
        ]
        new_speed = self._speed_spinbox.value()
        new_payload = self._payload_spinbox.value()
        new_max_payload = self._max_payload_spinbox.value()
        
        # Recreate robot with new config
        self._robot.dof_count = new_dof
        self._robot.link_lengths = new_link_lengths
        self._robot.joint_limits = new_joint_limits
        self._robot.max_angular_speed = new_speed
        self._robot.payload_kg = new_payload
        self._robot.max_payload_kg = new_max_payload
        self._robot.joint_angles = np.zeros(new_dof)
        self._robot.target_joint_angles = np.zeros(new_dof)
        
        self.accept()


class TaskEditDialog(QDialog):
    """Dialog for editing task waypoints"""
    
    def __init__(self, task: Task, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Edit Task: {task.name}")
        self.setGeometry(100, 100, 700, 500)
        self._task = task
        
        layout = QVBoxLayout(self)
        
        # Waypoint list
        list_label = QLabel("Waypoints:")
        layout.addWidget(list_label)
        
        self._waypoint_list = QListWidget()
        self._update_waypoint_list()
        layout.addWidget(self._waypoint_list)
        
        # Edit controls
        control_layout = QHBoxLayout()
        
        edit_btn = QPushButton("Edit Selected")
        add_btn = QPushButton("Add Waypoint")
        remove_btn = QPushButton("Remove Selected")
        
        edit_btn.clicked.connect(self._edit_waypoint)
        add_btn.clicked.connect(self._add_waypoint)
        remove_btn.clicked.connect(self._remove_waypoint)
        
        control_layout.addWidget(edit_btn)
        control_layout.addWidget(add_btn)
        control_layout.addWidget(remove_btn)
        layout.addLayout(control_layout)
        
        # OK/Cancel
        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("OK")
        cancel_btn = QPushButton("Cancel")
        ok_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)
    
    def _update_waypoint_list(self):
        """Refresh waypoint display"""
        self._waypoint_list.clear()
        for i, wp in enumerate(self._task.waypoints):
            text = f"{i}: {wp.label or f'({wp.x:.0f}, {wp.y:.0f})'} [{wp.action}] ({wp.dwell_time:.1f}s)"
            self._waypoint_list.addItem(text)
    
    def _edit_waypoint(self):
        """Edit selected waypoint"""
        idx = self._waypoint_list.currentRow()
        if idx < 0:
            QMessageBox.warning(self, "Edit", "Select a waypoint first")
            return
        
        wp = self._task.waypoints[idx]
        
        # Simple dialog for editing waypoint
        x, ok = QInputDialog.getDouble(self, "Edit X", "X position (mm):", wp.x, -1000, 1000, 0)
        if not ok:
            return
        
        y, ok = QInputDialog.getDouble(self, "Edit Y", "Y position (mm):", wp.y, -1000, 1000, 0)
        if not ok:
            return
        
        dwell, ok = QInputDialog.getDouble(self, "Edit Dwell", "Dwell time (s):", wp.dwell_time, 0, 10, 1)
        if not ok:
            return
        
        label, ok = QInputDialog.getText(self, "Edit Label", "Waypoint label:", text=wp.label)
        if not ok:
            return
        
        self._task.update_waypoint(idx, x, y, dwell, label)
        self._update_waypoint_list()
    
    def _add_waypoint(self):
        """Add new waypoint"""
        x, ok = QInputDialog.getDouble(self, "New Waypoint", "X position (mm):", 0, -1000, 1000, 0)
        if not ok:
            return
        y, ok = QInputDialog.getDouble(self, "New Waypoint", "Y position (mm):", 0, -1000, 1000, 0)
        if not ok:
            return
        
        self._task.add_waypoint(Waypoint(x, y, "MOVE", 0.5, f"Waypoint {len(self._task.waypoints)}"))
        self._update_waypoint_list()
    
    def _remove_waypoint(self):
        """Remove selected waypoint"""
        idx = self._waypoint_list.currentRow()
        if idx < 0:
            QMessageBox.warning(self, "Remove", "Select a waypoint first")
            return
        
        self._task.remove_waypoint(idx)
        self._update_waypoint_list()


def create_safety_zone_circles(parent: QGraphicsItem) -> tuple:
    """Create zone circles as children of parent (RobotBase). Local (0,0) = base center. Low Z.
    Zones ignore mouse so clicks pass through to scene for click-to-target.
    
    Visual hierarchy:
    - Green (800mm): Safe operation zone
    - Yellow (800mm): Warning zone - overlaps green, becomes opaque during reduced speed
    - Red (400mm): Stop zone - hard boundary, full emergency stop
    """
    def make_circle(r: float, color: QColor, alpha: int = 80) -> QGraphicsEllipseItem:
        item = QGraphicsEllipseItem(-r, -r, 2 * r, 2 * r)
        item.setPos(0, 0)
        item.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), alpha)))
        item.setPen(QPen(QColor(color.red(), color.green(), color.blue(), 150), 2))
        item.setZValue(Z_VALUE_ZONES)
        item.setParentItem(parent)
        item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        return item
    
    # Green: Normal operation (appears when state is NORMAL)
    green = make_circle(ZONE_GREEN_RADIUS, QColor(0, 200, 0), 20)
    # Yellow: Warning zone (appears when in REDUCED state)
    yellow = make_circle(ZONE_YELLOW_RADIUS, QColor(220, 180, 0), 50)
    # Red: Stop zone (appears when in STOP/COLLISION state)
    red = make_circle(ZONE_RED_RADIUS, QColor(220, 0, 0), 80)
    
    return green, yellow, red


class MainWindow(QMainWindow):
    """Main window with a single QGraphicsView showing FactoryScene."""

    def __init__(self, parent=None, test_mode: bool = False, robot: Robot | None = None):
        super().__init__(parent)
        self.setWindowTitle("SME Cobot Feasibility Simulator" + (" [TEST MODE]" if test_mode else ""))
        self.resize(900, 700)
        self._test_mode = test_mode

        # Robot created first so scene can use it for click-to-target.
        # Caller can provide a preconfigured Robot instance for custom DOF.
        if robot is not None:
            self._robot = robot
        else:
            if test_mode:
                self._robot = Robot(
                    dof_count=2,
                    link_lengths=[400.0, 300.0],
                    base_x=0.0,
                    base_y=0.0,
                    max_angular_speed=2.0,
                )
            else:
                self._robot = Robot(
                    dof_count=2,
                    link_lengths=[150.0, 120.0],
                    base_x=0.0,
                    base_y=0.0,
                    max_angular_speed=2.0,
                )
                self._robot.theta1 = 0.3
                self._robot.theta2 = 0.5
        self._scene = FactoryScene(self, robot=self._robot)
        self._view = FactoryView(self._scene, self)
        self._view.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._view.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        self._view.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self._view.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        # (0,0) at center, Y upward
        self._view.setTransform(QTransform.fromScale(1, -1))
        self._view.centerOn(0, 0)

        # Central widget: split view with side panel for controls
        central = QWidget()
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(4, 4, 4, 4)

        # Use a splitter so the user can resize or collapse the control panel
        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter)

        # Left side holds the graphics view only
        view_container = QWidget()
        view_layout = QVBoxLayout(view_container)
        view_layout.setContentsMargins(0, 0, 0, 0)
        view_layout.addWidget(self._view)
        # make sure the graphics view never becomes too narrow
        self._view.setMinimumWidth(400)
        splitter.addWidget(view_container)

        # Right side is the control panel widget (scrollable) so contents can grow vertically
        self._control_panel = QWidget()
        ctrl_layout = QVBoxLayout(self._control_panel)
        ctrl_layout.setContentsMargins(4, 4, 4, 4)
        # wrap control panel in a scroll area for better usability
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self._control_panel)
        # keep a reference to scroll area (used by automated tests)
        self._control_scroll = scroll
        splitter.addWidget(scroll)
        # use compact fonts inside the panel to conserve space
        self._control_panel.setStyleSheet("QLabel { font-size: 10px; } QPushButton { font-size: 10px; }")
        scroll.setMinimumWidth(200)
        scroll.setMaximumWidth(350)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        # mode label at top
        self._mode_label = QLabel("MODE: NORMAL")
        self._mode_label.setStyleSheet("font-weight: bold; font-size: 12px;")
        ctrl_layout.addWidget(self._mode_label)
        
        # Robot metrics
        self._units_label = QLabel("Robot — Units Completed: 0")
        self._uph_label = QLabel("Robot — Units per Hour: 0")
        self._cost_label = QLabel("Robot — Cost per Part: $0.00")
        ctrl_layout.addWidget(self._units_label)
        ctrl_layout.addWidget(self._uph_label)
        ctrl_layout.addWidget(self._cost_label)
        
        # Comparison mode toggle
        self._comparison_mode = False
        self._comparison_toggle = QPushButton("Enable Comparison Mode")
        self._comparison_toggle.clicked.connect(self._on_toggle_comparison)
        ctrl_layout.addWidget(self._comparison_toggle)
        
        # Manual metrics (hidden initially)
        self._manual_units_label = QLabel("Manual — Units Completed: 0")
        self._manual_uph_label = QLabel("Manual — Units per Hour: 0")
        self._manual_cost_label = QLabel("Manual — Cost per Part: $0.00")
        self._manual_units_label.setVisible(False)
        self._manual_uph_label.setVisible(False)
        self._manual_cost_label.setVisible(False)
        ctrl_layout.addWidget(self._manual_units_label)
        ctrl_layout.addWidget(self._manual_uph_label)
        ctrl_layout.addWidget(self._manual_cost_label)
        
        # ROI Dashboard section with toggle to collapse details
        ctrl_layout.addSpacing(10)
        roi_title = QLabel("INVESTMENT ANALYSIS")
        roi_title.setStyleSheet("font-weight: bold; font-size: 11px; color: #333;")
        ctrl_layout.addWidget(roi_title)
        self._roi_visible = False
        self._roi_toggle_btn = QPushButton("Show ROI Details")
        self._roi_toggle_btn.clicked.connect(self._on_toggle_roi)
        ctrl_layout.addWidget(self._roi_toggle_btn)
        
        self._annual_manual_cost_label = QLabel("Annual Manual Cost: $0.00")
        self._annual_robot_cost_label = QLabel("Annual Robot Cost: $0.00")
        self._annual_savings_label = QLabel("Annual Savings: $0.00")
        self._payback_label = QLabel("Payback Period: ∞ months")
        self._five_year_label = QLabel("5-Year Net Savings: $0.00")
        self._feasibility_label = QLabel("Feasibility: —")
        self._feasibility_label.setStyleSheet("font-weight: bold; color: #666;")
        for lbl in [
            self._annual_manual_cost_label,
            self._annual_robot_cost_label,
            self._annual_savings_label,
            self._payback_label,
            self._five_year_label,
            self._feasibility_label,
        ]:
            ctrl_layout.addWidget(lbl)
            lbl.setVisible(False)
        
        # Export button (hidden until ROI visible)
        self._export_btn = QPushButton("Export Feasibility Report")
        self._export_btn.clicked.connect(self._on_export_report)
        self._export_btn.setVisible(False)
        ctrl_layout.addWidget(self._export_btn)
        
        # Task Engine section
        ctrl_layout.addSpacing(10)
        task_title = QLabel("TASK MANAGEMENT")
        task_title.setStyleSheet("font-weight: bold; font-size: 11px; color: #333;")
        ctrl_layout.addWidget(task_title)
        
        task_row = QHBoxLayout()
        task_row.addWidget(QLabel("Task Template:"))
        self._task_template_combo = QComboBox()
        self._task_template_combo.addItems(list(TASK_TEMPLATES.keys()))
        self._task_template_combo.currentTextChanged.connect(self._on_task_template_changed)
        task_row.addWidget(self._task_template_combo)
        
        self._task_edit_btn = QPushButton("Edit Task")
        self._task_edit_btn.clicked.connect(self._on_edit_task)
        ctrl_layout.addLayout(task_row)
        ctrl_layout.addWidget(self._task_edit_btn)
        
        # Task Metrics Display
        self._cycle_time_label = QLabel("Cycle Time: — s")
        self._throughput_label = QLabel("Throughput: — parts/hr")
        self._utilization_label = QLabel("Utilization: —%")
        ctrl_layout.addWidget(self._cycle_time_label)
        ctrl_layout.addWidget(self._throughput_label)
        ctrl_layout.addWidget(self._utilization_label)
        
        # Safety Status Display
        ctrl_layout.addSpacing(10)
        safety_title = QLabel("SAFETY STATUS")
        safety_title.setStyleSheet("font-weight: bold; font-size: 11px; color: #333;")
        ctrl_layout.addWidget(safety_title)
        
        self._safety_state_label = QLabel("Safety: NORMAL ✓")
        self._safety_state_label.setStyleSheet("color: #00b400; font-weight: bold;")
        self._min_distance_label = QLabel("Min Distance: — mm")
        self._collision_alert_label = QLabel("Collisions: —")
        
        ctrl_layout.addWidget(self._safety_state_label)
        ctrl_layout.addWidget(self._min_distance_label)
        ctrl_layout.addWidget(self._collision_alert_label)
        
        # Control buttons
        btn_row = QHBoxLayout()
        self._config_btn = QPushButton("Configure Robot")
        self._config_btn.clicked.connect(self._on_configure_robot)
        self._start_btn = QPushButton("Start Simulation")
        self._stop_btn = QPushButton("Stop Simulation")
        self._start_btn.clicked.connect(self._on_start_mission)
        self._stop_btn.clicked.connect(self._on_stop_mission)
        btn_row.addWidget(self._config_btn)
        btn_row.addWidget(self._start_btn)
        btn_row.addWidget(self._stop_btn)
        ctrl_layout.addLayout(btn_row)
        
        # finally, assign central widget after splitter configuration
        self.setCentralWidget(central)
        self._analytics = SessionAnalytics()
        
        def on_unit_completed():
            self._analytics.increment_unit()
            if self._current_task and self._robot._last_cycle_time > 0:
                self._on_task_cycle_complete(self._current_task, self._robot._last_cycle_time)
        
        self._robot.on_unit_completed = on_unit_completed

        # Task Engine
        self._task_engine = TaskEngine()
        self._current_task: Optional[Task] = None
        self._task_start_time = 0.0
        self._task_engine.on_cycle_complete = self._on_task_cycle_complete
        
        # Load initial task template
        self._current_task = self._task_engine.load_template("pick_and_place")
        self._robot.load_task_mode(self._current_task)

        # Manual worker for comparison (fair baseline: human slightly faster initially)
        self._manual_worker = ManualWorker(base_cycle_time=7.0)  # 7s per cycle (human)
        self._robot_cycle_time = 8.0  # ~8s per cycle (robot with acceleration)
        
        # Financial model for ROI analysis
        self._financial_model = FinancialModel()
        self._ideal_robot_uph = 450.0  # Baseline (no safety slowdown); calibrated from tests
        self._speed_scale_cumsum = 0.0  # Cumulative speed scale for averaging
        self._speed_scale_samples = 0   # Number of samples
        
        # Initialize ROI Engine with default assumptions
        self._roi_engine = ROIEngine()
        self._last_roi_result = None  # Cache for current ROI analysis

        # Layout builder: track placed elements and enforce single-type constraint
        self._placed_elements = {}  # {element_type: item} — one per type
        self._scene.set_element_dropped_callback(self._on_element_dropped_on_scene)

        # Start with an empty grid — no default layout items
        # User drags from palette to populate workspace
        self._worktable = None
        self._conveyor = None
        self._cnc = None
        self._human_zone = None

        # Robot base at (0,0) with local origin at center; arm and zones are its children
        self._robot_base_item = create_robot_base_item(
            self._robot.base_x, self._robot.base_y, 40
        )
        self._scene.addItem(self._robot_base_item)

        # Safety zones as children of robot base (move with base)
        self._zone_green, self._zone_yellow, self._zone_red = create_safety_zone_circles(
            self._robot_base_item
        )
        self._safety_manager = SafetyManager()

        # Reach visualization (attached to base) and human proximity visual
        self._reach_circle = create_reach_circle(self._robot_base_item, sum(self._robot.link_lengths))
        # Human proximity zone (visual only) — updated per-frame
        self._human_zone_visual = QGraphicsEllipseItem(-200, -200, 400, 400)
        self._human_zone_visual.setBrush(QBrush(QColor(255, 180, 0, 40)))
        self._human_zone_visual.setPen(QPen(QColor(200, 140, 0, 120), 1))
        self._human_zone_visual.setZValue(Z_VALUE_ZONES)
        self._human_zone_visual.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self._scene.addItem(self._human_zone_visual)

        # Collaboration overlap area (path item) — updated per-frame
        self._collab_zone = QGraphicsPathItem()
        self._collab_zone.setBrush(QBrush(QColor(0, 200, 0, 80)))
        self._collab_zone.setPen(QPen(QColor(0, 150, 0, 180), 1))
        self._collab_zone.setZValue(Z_VALUE_ZONES + 1)
        self._collab_zone.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self._scene.addItem(self._collab_zone)
        
        # Collision event marker (visualizes most recent intrusion event)
        self._collision_marker = QGraphicsEllipseItem(-20, -20, 40, 40)
        self._collision_marker.setBrush(QBrush(QColor(255, 0, 0, 0)))  # Transparent initially
        self._collision_marker.setPen(QPen(QColor(255, 0, 0, 200), 2))
        self._collision_marker.setZValue(Z_VALUE_DRAGGABLES + 1)
        self._collision_marker.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self._scene.addItem(self._collision_marker)
        self._collision_marker_timer = 0  # Countdown for visibility
        
        # Zone boundary indicator (visualizes zone transitions)
        self._zone_boundary_marker = QGraphicsPathItem()
        self._zone_boundary_marker.setBrush(QBrush(QColor(0, 0, 0, 0)))
        self._zone_boundary_marker.setPen(QPen(QColor(255, 255, 0, 150), 2, Qt.PenStyle.DashLine))
        self._zone_boundary_marker.setZValue(Z_VALUE_ZONES - 2)
        self._zone_boundary_marker.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self._scene.addItem(self._zone_boundary_marker)

        # Arm links as children of robot base; geometry in local (base) coords
        # Create line items dynamically for all DOF
        self._link_lines = []
        colors = [
            QColor(60, 60, 60), QColor(80, 80, 80), QColor(100, 100, 100),
            QColor(120, 120, 120), QColor(140, 140, 140), QColor(160, 160, 160)
        ]
        for i in range(self._robot.dof_count):
            line = QGraphicsLineItem(0, 0, 0, 0)
            line.setPen(QPen(colors[min(i, len(colors) - 1)], 4))
            line.setParentItem(self._robot_base_item)
            self._link_lines.append(line)
        
        # Legacy link accessors for backward compatibility (2-DOF)
        self._link1_line = self._link_lines[0] if len(self._link_lines) > 0 else None
        self._link2_line = self._link_lines[1] if len(self._link_lines) > 1 else None
        
        self._ee_marker = QGraphicsEllipseItem(-12, -12, 24, 24)
        self._ee_marker.setBrush(QBrush(QColor(80, 80, 80)))
        self._ee_marker.setPen(QPen(QColor(60, 60, 60), 2))
        self._ee_marker.setParentItem(self._robot_base_item)
        self._ee_marker.setZValue(1)

        self._human_proxy = HumanProxy(300.0, 200.0, 50)
        self._human_proxy.setZValue(Z_VALUE_DRAGGABLES)
        self._scene.addItem(self._human_proxy)

        self.update_robot_visual()

        # Fix mirrored text labels after Y-axis flip
        for item in self._scene.items():
            if isinstance(item, QGraphicsSimpleTextItem):
                item.setFlag(QGraphicsSimpleTextItem.GraphicsItemFlag.ItemIgnoresTransformations)

        # Simulation loop: drive joint motion toward targets (~60 FPS)
        self._simulation_timer = QTimer(self)
        self._simulation_timer.timeout.connect(self._update_simulation)
        self._simulation_timer.start(SIMULATION_INTERVAL_MS)

        if test_mode:
            self._visual_test_index = 0
            self._visual_test_timer = QTimer(self)
            self._visual_test_timer.timeout.connect(self._on_visual_test_tick)
            self._visual_test_timer.start(VISUAL_TEST_INTERVAL_MS)

        # Layout status label in control panel to show placed elements
        self._layout_status_label = QLabel("Placed: (empty)")
        self._layout_status_label.setStyleSheet("font-size: 9px; color: #666;")
        ctrl_layout.addSpacing(10)
        layout_title = QLabel("LAYOUT BUILDER")
        layout_title.setStyleSheet("font-weight: bold; font-size: 11px;")
        ctrl_layout.addWidget(layout_title)
        ctrl_layout.addWidget(self._layout_status_label)
        
        open_builder_btn = QPushButton("Open Layout Builder")
        open_builder_btn.clicked.connect(self.open_layout_builder)
        ctrl_layout.addWidget(open_builder_btn)
        
        ctrl_layout.addStretch()
        self.setCentralWidget(central)

    def _on_element_dropped_on_scene(self, element_type: str, x: float, y: float) -> None:
        """Handle element dropped from palette onto the scene.
        
        Enforces single-element-per-type constraint.
        """
        # Check if we already have this type of element placed
        if element_type in self._placed_elements:
            QMessageBox.warning(
                self,
                "Element Already Placed",
                f"Only one {element_type} can be placed. Remove the existing one first.",
            )
            return

        # Create the element based on type
        item = None
        if element_type == "WORKTABLE":
            item = create_worktable_item(x - 100, y - 40, on_double=self._edit_item_dimensions)
            self._worktable = item
        elif element_type == "CONVEYOR":
            item = create_conveyor_item(x - 150, y - 20, on_double=self._edit_item_dimensions)
            self._conveyor = item
        elif element_type == "CNC":
            item = create_cnc_item(x - 80, y - 60, on_double=self._edit_item_dimensions)
            self._cnc = item
        elif element_type == "HUMAN":
            # Create human zone as a circle
            item = HumanProxy(x, y, 100)
            self._human_zone = item

        if item:
            self._scene.addItem(item)
            self._placed_elements[element_type] = item
            self._update_element_removal_panel()

    def _update_element_removal_panel(self) -> None:
        """Update the control panel to show status of placed elements."""
        placed_str = ", ".join(self._placed_elements.keys())
        if placed_str:
            self._layout_status_label.setText(f"Placed: {placed_str}")
        else:
            self._layout_status_label.setText("Placed: (empty)")

    def _remove_element(self, element_type: str) -> None:
        """Remove a placed element from the scene."""
        if element_type not in self._placed_elements:
            return

        item = self._placed_elements[element_type]
        self._scene.removeItem(item)
        del self._placed_elements[element_type]

        # Clear reference
        if element_type == "WORKTABLE":
            self._worktable = None
        elif element_type == "CONVEYOR":
            self._conveyor = None
        elif element_type == "CNC":
            self._cnc = None
        elif element_type == "HUMAN":
            self._human_zone = None

        self._update_element_removal_panel()

    def open_layout_builder(self) -> None:
        """Open the layout builder palette window."""
        from layout_builder import LayoutBuilderPalette

        palette = LayoutBuilderPalette(self)
        palette.exec()

        # Check if reset was requested
        if palette.was_reset_requested():
            for elem_type in list(self._placed_elements.keys()):
                self._remove_element(elem_type)
            self._update_element_removal_panel()

    def _update_simulation(self) -> None:
        """Timer callback: sync base from item, safety, speed scale, step robot, refresh visual."""
        # Sync robot model base from graphics item (when user drags RobotBase)
        bp = self._robot_base_item.scenePos()
        self._robot.base_x = bp.x()
        self._robot.base_y = bp.y()
        robot_base = (self._robot.base_x, self._robot.base_y)
        pos = self._human_proxy.scenePos()
        human_pos = (pos.x(), pos.y())
        
        # Enhanced collision detection with robot link positions
        robot_positions = self._robot.forward_kinematics()
        self._safety_manager.get_safety_state(robot_positions, human_pos, robot_base)
        self._robot.current_speed_scale = self._safety_manager.get_speed_scale()
        
        # Update zone colors based on safety state
        self._update_safety_zone_colors()
        
        # Update safety status display
        self._update_safety_display()
        
        # Track cumulative speed scale for ROI safety factor calculation
        self._speed_scale_cumsum += self._robot.current_speed_scale
        self._speed_scale_samples += 1
        
        self._robot.step(SIMULATION_DT)
        
        # Update manual worker if comparison mode enabled (unaffected by safety)
        if self._comparison_mode:
            self._manual_worker.update(SIMULATION_DT)
        
        self._update_mode_label()
        self._update_robot_color_by_safety()
        self._update_analytics_labels()
        self._update_roi_engine_from_simulation()  # Feed live data to ROI engine
        # Update reach circle in case link lengths changed (or base moved)
        reach_r = sum(self._robot.link_lengths)
        try:
            self._reach_circle.setRect(-reach_r, -reach_r, 2 * reach_r, 2 * reach_r)
        except Exception:
            pass

        # Update human proximity visual to follow human proxy
        human_center = self._human_proxy.scenePos()
        human_zone_r = 200.0
        self._human_zone_visual.setRect(-human_zone_r, -human_zone_r, 2 * human_zone_r, 2 * human_zone_r)
        self._human_zone_visual.setPos(human_center)

        # Compute collaboration overlap (intersection) and update path item
        try:
            reach_center = self._robot_base_item.scenePos()
            reach_path = QPainterPath()
            reach_path.addEllipse(reach_center.x() - reach_r, reach_center.y() - reach_r, 2 * reach_r, 2 * reach_r)
            human_path = QPainterPath()
            human_path.addEllipse(human_center.x() - human_zone_r, human_center.y() - human_zone_r, 2 * human_zone_r, 2 * human_zone_r)
            inter = reach_path.intersected(human_path)
            self._collab_zone.setPath(inter)
        except Exception:
            pass
        
        # Update collision event marker visualization
        self._update_collision_marker(human_pos, robot_base)

        self.update_robot_visual()
    
    def _update_collision_marker(self, human_pos: tuple[float, float], robot_base: tuple[float, float]) -> None:
        """Update collision marker position and visibility based on recent events.
        
        Shows a pulsing indicator at the human position when zone transitions occur.
        """
        state = self._safety_manager.current_state
        event_count = len(self._safety_manager.collision_events)
        
        if event_count > 0 and state != SAFETY_NORMAL:
            # Show marker at human position
            self._collision_marker.setPos(human_pos[0] - 20, human_pos[1] - 20)
            
            # Color and pulsing based on severity
            if state == SAFETY_COLLISION:
                # Emergency: dark red, pulsing rapidly
                base_opacity = 200
                pulse_intensity = int(100 * (0.5 + 0.5 * (self._collision_marker_timer % 200) / 100.0))
            elif state == SAFETY_STOP:
                # Intruion: bright red
                base_opacity = 150
                pulse_intensity = 200
            else:  # REDUCED
                # Warning: orange
                base_opacity = 100
                pulse_intensity = 150
            
            # Set pulsing effect
            current_opacity = base_opacity + int((255 - base_opacity) * 0.5 * (1 + math.sin(self._collision_marker_timer * 0.01)))
            self._collision_marker.setBrush(QBrush(QColor(255, 100, 0, max(0, min(200, current_opacity)))))
            self._collision_marker.setPen(QPen(QColor(255, 50, 0, 255), 3))
            self._collision_marker_timer += 1
        else:
            # No active event; hide marker
            self._collision_marker.setBrush(QBrush(QColor(255, 0, 0, 0)))
            self._collision_marker.setPen(QPen(QColor(255, 0, 0, 0), 1))
            self._collision_marker_timer = 0

    def _update_safety_zone_colors(self) -> None:
        """Update safety zone colors and opacity based on current safety state.
        
        Visual feedback hierarchy:
        - NORMAL: Green zone bright, yellow/red dim
        - REDUCED: Green dim, yellow bright (warning)
        - STOP/COLLISION: Red bright, others dim (emergency)
        """
        state = self._safety_manager.current_state
        
        if hasattr(self, '_zone_green') and hasattr(self, '_zone_yellow') and hasattr(self, '_zone_red'):
            # Green zone (safe): bright in NORMAL, dim otherwise
            if state == SAFETY_NORMAL:
                self._zone_green.setBrush(QBrush(QColor(0, 220, 0, 40)))
                self._zone_green.setPen(QPen(QColor(0, 180, 0, 200), 3))
            else:
                self._zone_green.setBrush(QBrush(QColor(50, 50, 50, 10)))
                self._zone_green.setPen(QPen(QColor(30, 30, 30, 80), 1))
            
            # Yellow zone (warning): bright in REDUCED, dim otherwise
            if state == SAFETY_REDUCED:
                self._zone_yellow.setBrush(QBrush(QColor(255, 200, 0, 60)))
                self._zone_yellow.setPen(QPen(QColor(220, 160, 0, 220), 3))
            else:
                self._zone_yellow.setBrush(QBrush(QColor(50, 50, 50, 10)))
                self._zone_yellow.setPen(QPen(QColor(30, 30, 30, 80), 1))
            
            # Red zone (stop/collision): bright in STOP or COLLISION, dim otherwise
            if state in [SAFETY_STOP, SAFETY_COLLISION]:
                self._zone_red.setBrush(QBrush(QColor(255, 0, 0, 100)))
                self._zone_red.setPen(QPen(QColor(200, 0, 0, 220), 4))
            else:
                self._zone_red.setBrush(QBrush(QColor(50, 50, 50, 10)))
                self._zone_red.setPen(QPen(QColor(30, 30, 30, 80), 1))
        
        # Color-code the robot arm based on safety state with clear visual hierarchy
        if hasattr(self, '_link_lines'):
            if state == SAFETY_COLLISION:
                # Emergency: dark red, thick
                arm_color = QColor(180, 0, 0)
                arm_width = 4
            elif state == SAFETY_STOP:
                # Stop: bright red, thick
                arm_color = QColor(255, 50, 50)
                arm_width = 3
            elif state == SAFETY_REDUCED:
                # Warning: orange/yellow, medium
                arm_color = QColor(255, 180, 0)
                arm_width = 2
            else:  # NORMAL
                # Normal: green, thin
                arm_color = QColor(100, 220, 100)
                arm_width = 1
            
            for line in self._link_lines:
                line.setPen(QPen(arm_color, arm_width))

    def _update_safety_display(self) -> None:
        """Update safety status labels in UI with detailed event information.
        
        Shows:
        - Current safety state with visual indicator
        - Minimum distance to collision
        - Event count with location information (which link collided)
        """
        state = self._safety_manager.current_state
        
        # Update state label with appropriate styling and icon
        if state == SAFETY_COLLISION:
            self._safety_state_label.setText("⛔ COLLISION — EMERGENCY STOP")
            self._safety_state_label.setStyleSheet(
                "color: #ffffff; background-color: #800000; font-weight: bold; "
                "padding: 6px; border-radius: 3px; font-size: 11px;"
            )
        elif state == SAFETY_STOP:
            self._safety_state_label.setText("🛑 INTRUSION — ZONE BREACH (FULL STOP)")
            self._safety_state_label.setStyleSheet(
                "color: #ffffff; background-color: #cc0000; font-weight: bold; "
                "padding: 6px; border-radius: 3px; font-size: 11px;"
            )
        elif state == SAFETY_REDUCED:
            self._safety_state_label.setText("⚠ WARNING — ENTERING WARNING ZONE (30% SPEED)")
            self._safety_state_label.setStyleSheet(
                "color: #000000; background-color: #ffcc00; font-weight: bold; "
                "padding: 6px; border-radius: 3px; font-size: 11px;"
            )
        else:  # NORMAL
            self._safety_state_label.setText("✓ NORMAL — SAFE ZONE (100% SPEED)")
            self._safety_state_label.setStyleSheet(
                "color: #ffffff; background-color: #00b400; font-weight: bold; "
                "padding: 6px; border-radius: 3px; font-size: 11px;"
            )
        
        # Update minimum distance with color coding
        if self._safety_manager.min_distance != float('inf'):
            dist = self._safety_manager.min_distance
            # Color code by proximity
            if state == SAFETY_COLLISION:
                color = "#800000"
            elif state == SAFETY_STOP:
                color = "#cc0000"
            elif state == SAFETY_REDUCED:
                color = "#cc6600"
            else:
                color = "#00b400" if dist > ZONE_GREEN_RADIUS else "#ccaa00"
            
            self._min_distance_label.setText(f"Min Distance: {dist:.1f} mm")
            self._min_distance_label.setStyleSheet(f"color: {color}; font-weight: bold;")
        else:
            self._min_distance_label.setText("Min Distance: — mm")
            self._min_distance_label.setStyleSheet("color: #00b400;")
        
        # Update collision event count with detailed information
        event_count = len(self._safety_manager.collision_events)
        if event_count > 0:
            latest = self._safety_manager.get_latest_event()
            
            # Build detailed event description
            if latest.link_index >= 0:
                location = f"Link {latest.link_index + 1}"
            else:
                location = "Robot Base"
            
            event_desc = f"{location}"
            alert_text = f"Events: {event_count} — Latest: {latest.event_type} ({event_desc})"
            
            # Color code by severity of latest event
            if latest.event_type == "COLLISION":
                alert_color = "#800000"
                alert_bg = "background-color: #ffe0e0;"
            elif latest.event_type == "INTRUSION":
                alert_color = "#cc0000"
                alert_bg = "background-color: #ffcccc;"
            else:  # WARNING
                alert_color = "#cc6600"
                alert_bg = "background-color: #ffe6cc;"
            
            self._collision_alert_label.setText(alert_text)
            self._collision_alert_label.setStyleSheet(
                f"color: {alert_color}; font-weight: bold; {alert_bg} padding: 4px; border-radius: 2px;"
            )
        else:
            self._collision_alert_label.setText("✓ No Events")
            self._collision_alert_label.setStyleSheet(
                "color: #00b400; font-weight: bold; padding: 4px; border-radius: 2px;"
            )

    def _on_start_mission(self) -> None:
        self._robot.start_mission([MISSION_POINT_A, MISSION_POINT_B])
        self._analytics.start_session()
        # Reset manual worker to start of comparison (if enabled)
        if self._comparison_mode:
            self._manual_worker.reset()
        # Reset safety factor tracking
        self._speed_scale_cumsum = 0.0
        self._speed_scale_samples = 0

    def _on_stop_mission(self) -> None:
        self._robot.stop_mission()

    def _on_task_template_changed(self, template_name: str) -> None:
        """Load selected task template"""
        self._current_task = self._task_engine.load_template(template_name)
        if self._current_task:
            self._robot.load_task_mode(self._current_task)
            self._update_task_metrics()

    def _on_edit_task(self) -> None:
        """Open task editing dialog"""
        if not self._current_task:
            return
        dialog = TaskEditDialog(self._current_task, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # Reload task after editing
            self._robot.load_task_mode(self._current_task)
            self._update_task_metrics()

    def _on_task_cycle_complete(self, task: Task, cycle_time: float) -> None:
        """Called when a task cycle completes"""
        self._task_engine.record_cycle_time(cycle_time)
        self._update_task_metrics()

    def _update_task_metrics(self) -> None:
        """Update task metrics display"""
        if not self._task_engine or not self._current_task:
            return
        
        avg_cycle = self._task_engine.get_avg_cycle_time()
        throughput = self._task_engine.get_throughput()
        total_reach = sum(self._robot.link_lengths)
        utilization = self._task_engine.get_utilization(
            safety_factor=min(1.0, self._robot.current_speed_scale)
        )
        
        if avg_cycle > 0:
            self._cycle_time_label.setText(f"Cycle Time: {avg_cycle:.2f} s")
        else:
            self._cycle_time_label.setText("Cycle Time: — s")
        
        if throughput > 0:
            self._throughput_label.setText(f"Throughput: {throughput:.1f} parts/hr")
        else:
            self._throughput_label.setText("Throughput: — parts/hr")
        
        self._utilization_label.setText(f"Utilization: {utilization:.1f}%")

    def _on_toggle_comparison(self) -> None:
        """Toggle comparison mode on/off."""
        self._comparison_mode = not self._comparison_mode
        if self._comparison_mode:
            self._comparison_toggle.setText("Disable Comparison Mode")
            self._manual_units_label.setVisible(True)
            self._manual_uph_label.setVisible(True)
            self._manual_cost_label.setVisible(True)
            self._manual_worker.reset()
        else:
            self._comparison_toggle.setText("Enable Comparison Mode")
            self._manual_units_label.setVisible(False)
            self._manual_uph_label.setVisible(False)
            self._manual_cost_label.setVisible(False)

    def _on_toggle_roi(self) -> None:
        """Show or hide ROI detail labels in the control panel."""
        self._roi_visible = not self._roi_visible
        # toggle visibility of every ROI-related widget
        for widget in (
            self._annual_manual_cost_label,
            self._annual_robot_cost_label,
            self._annual_savings_label,
            self._payback_label,
            self._five_year_label,
            self._feasibility_label,
            self._export_btn,
        ):
            widget.setVisible(self._roi_visible)
        self._roi_toggle_btn.setText("Hide ROI Details" if self._roi_visible else "Show ROI Details")

    def _on_configure_robot(self) -> None:
        """Open robot configuration dialog."""
        dialog = RobotConfigDialog(self._robot, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # Recreate link lines if DOF changed
            old_dof = len(self._link_lines)
            new_dof = self._robot.dof_count
            
            if old_dof != new_dof:
                # Remove old lines
                for line in self._link_lines:
                    if line.parentItem() == self._robot_base_item:
                        line.setParentItem(None)
                
                # Create new lines
                self._link_lines = []
                colors = [
                    QColor(60, 60, 60), QColor(80, 80, 80), QColor(100, 100, 100),
                    QColor(120, 120, 120), QColor(140, 140, 140), QColor(160, 160, 160)
                ]
                for i in range(new_dof):
                    line = QGraphicsLineItem(0, 0, 0, 0)
                    line.setPen(QPen(colors[min(i, len(colors) - 1)], 4))
                    line.setParentItem(self._robot_base_item)
                    self._link_lines.append(line)
                
                # Update legacy accessors
                self._link1_line = self._link_lines[0] if len(self._link_lines) > 0 else None
                self._link2_line = self._link_lines[1] if len(self._link_lines) > 1 else None
            
            # Update reach circle to reflect new link lengths
            reach_r = sum(self._robot.link_lengths)
            self._reach_circle.setRect(-reach_r, -reach_r, 2 * reach_r, 2 * reach_r)
            # Reset animation
            self.update_robot_visual()

    def _edit_item_dimensions(self, item: QGraphicsItem) -> None:
        """Open a simple dialog to edit width/height of a selected layout item.

        Works for rectangular items and circle items.
        """
        # Determine current size
        if isinstance(item, QGraphicsRectItem) or hasattr(item, 'rect'):
            try:
                rect = item.rect()
            except Exception:
                rect = QRectF(0, 0, 100, 50)
            w = rect.width()
            h = rect.height()
            new_w, ok = QInputDialog.getDouble(self, "Edit Width", "Width (mm):", w, 10.0, 5000.0, 1)
            if not ok:
                return
            new_h, ok2 = QInputDialog.getDouble(self, "Edit Height", "Height (mm):", h, 10.0, 5000.0, 1)
            if not ok2:
                return
            item.setRect(0, 0, new_w, new_h)
            # Recenter label children if present
            for c in item.childItems():
                if isinstance(c, QGraphicsSimpleTextItem):
                    c.setPos(new_w / 2 - c.boundingRect().width() / 2, new_h / 2 - c.boundingRect().height() / 2)
        elif isinstance(item, QGraphicsEllipseItem):
            try:
                rect = item.rect()
            except Exception:
                rect = QRectF(-25, -25, 50, 50)
            d = rect.width()
            new_d, ok = QInputDialog.getDouble(self, "Edit Diameter", "Diameter (mm):", d, 10.0, 2000.0, 1)
            if not ok:
                return
            # center-preserving resize
            item.setRect(-new_d / 2, -new_d / 2, new_d, new_d)
            for c in item.childItems():
                if isinstance(c, QGraphicsSimpleTextItem):
                    c.setPos(-c.boundingRect().width() / 2, -c.boundingRect().height() / 2)

    def _on_export_report(self) -> None:
        """Open ROI Configuration Dialog for professional feasibility analysis."""
        # Calculate average safety slowdown from simulation
        if self._speed_scale_samples > 0:
            avg_speed_scale = self._speed_scale_cumsum / self._speed_scale_samples
        else:
            avg_speed_scale = 1.0
        
        # Update ROI engine assumptions with current simulation data
        self._roi_engine.assumptions.avg_safety_slowdown = avg_speed_scale
        
        # Open interactive ROI configuration dialog
        dialog = ROIConfigDialog(self._roi_engine, parent=self)
        dialog.exec()

    def _update_mode_label(self) -> None:
        state = self._safety_manager.current_state
        if state == "NORMAL":
            self._mode_label.setText("MODE: NORMAL")
        elif state == "REDUCED":
            self._mode_label.setText("MODE: REDUCED SPEED")
        else:
            self._mode_label.setText("MODE: STOP")

    def _update_analytics_labels(self) -> None:
        robot_uph = self._analytics.get_units_per_hour()
        robot_cost = cost_per_part(ROBOT_OPERATIONAL_COST, robot_uph)
        self._units_label.setText(f"Robot — Units Completed: {self._analytics.completed_units}")
        self._uph_label.setText(f"Robot — Units per Hour: {robot_uph:.1f}")
        self._cost_label.setText(f"Robot — Cost per Part: ${robot_cost:.2f}")
        
        if self._comparison_mode:
            manual_uph = self._manual_worker.units_per_hour()
            manual_cost = cost_per_part(HUMAN_HOURLY_WAGE, manual_uph)
            self._manual_units_label.setText(f"Manual — Units Completed: {self._manual_worker.completed_units}")
            self._manual_uph_label.setText(f"Manual — Units per Hour: {manual_uph:.1f}")
            self._manual_cost_label.setText(f"Manual — Cost per Part: ${manual_cost:.2f}")
            
            # Calculate ROI metrics
            safety_factor = 1.0
            if self._speed_scale_samples > 0:
                avg_speed_scale = self._speed_scale_cumsum / self._speed_scale_samples
                safety_factor = avg_speed_scale
            
            manual_annual = self._financial_model.annual_manual_cost(manual_cost, manual_uph)
            robot_annual = self._financial_model.annual_robot_cost(
                robot_cost, robot_uph, safety_factor
            )
            annual_savings = manual_annual - robot_annual
            payback_months = self._financial_model.calculate_payback_months(
                manual_annual, robot_annual
            )
            five_year_net = self._financial_model.five_year_savings(annual_savings)
            
            # Determine feasibility and color
            if payback_months < 18:
                feasibility_text = "✓ Highly Recommended: Strategic Advantage"
                color = "color: #00AA00; font-weight: bold;"  # Green
            elif payback_months <= 30:
                feasibility_text = "⚠ Moderate Feasibility: Layout Optimization Recommended"
                color = "color: #CCAA00; font-weight: bold;"  # Yellow
            else:
                feasibility_text = "✗ Low Feasibility: Reassess Workflow"
                color = "color: #CC0000; font-weight: bold;"  # Red
            
            # Format payback period display
            if payback_months == float("inf"):
                payback_str = "∞ months"
            else:
                payback_str = f"{payback_months:.1f} months"
            
            # Update ROI labels
            self._annual_manual_cost_label.setText(f"Annual Manual Cost: ${manual_annual:,.2f}")
            self._annual_robot_cost_label.setText(f"Annual Robot Cost: ${robot_annual:,.2f}")
            self._annual_savings_label.setText(f"Annual Savings: ${annual_savings:,.2f}")
            self._payback_label.setText(f"Payback Period: {payback_str}")
            self._five_year_label.setText(f"5-Year Net Savings: ${five_year_net:,.2f}")
            self._feasibility_label.setText(feasibility_text)
            self._feasibility_label.setStyleSheet(color)
    
    def _update_roi_engine_from_simulation(self) -> None:
        """Update ROI Engine with current simulation data for real-time analysis.
        
        This method feeds live metrics from the simulation into the ROI engine,
        enabling instant recalculation when parameters or safety conditions change.
        """
        # Calculate safety slowdown factor from running simulation
        if self._speed_scale_samples > 0:
            avg_speed_scale = self._speed_scale_cumsum / self._speed_scale_samples
        else:
            avg_speed_scale = 1.0
        
        # Update ROI engine's safety slowdown assumption
        self._roi_engine.assumptions.avg_safety_slowdown = avg_speed_scale
        
        # Calculate current metrics
        robot_uph = self._analytics.get_units_per_hour()
        manual_uph = self._manual_worker.units_per_hour() if self._comparison_mode else 0.0
        
        # Update task metrics if available
        if robot_uph > 0:
            self._roi_engine.assumptions.robot_cycle_time_seconds = 3600.0 / robot_uph
        if manual_uph > 0:
            self._roi_engine.assumptions.manual_cycle_time_seconds = 3600.0 / manual_uph
        
        # Cache the result for later use
        try:
            self._last_roi_result = self._roi_engine.run_full_analysis(avg_speed_scale)
        except Exception as e:
            print(f"DEBUG: ROI calculation error: {e}")

    def _update_robot_color_by_safety(self) -> None:
        state = self._safety_manager.current_state
        if state == "NORMAL":
            colors = [
                QColor(60, 60, 60), QColor(80, 80, 80), QColor(100, 100, 100),
                QColor(120, 120, 120), QColor(140, 140, 140), QColor(160, 160, 160)
            ]
        elif state == "REDUCED":
            colors = [
                QColor(180, 140, 0), QColor(200, 160, 0), QColor(200, 160, 20),
                QColor(200, 160, 40), QColor(200, 160, 60), QColor(200, 160, 80)
            ]
        else:  # STOP
            colors = [
                QColor(180, 0, 0), QColor(200, 0, 0), QColor(200, 20, 0),
                QColor(200, 40, 0), QColor(200, 60, 0), QColor(200, 80, 0)
            ]
        
        for i, line in enumerate(self._link_lines):
            line.setPen(QPen(colors[min(i, len(colors) - 1)], 4))

    def _on_visual_test_tick(self) -> None:
        """Cycle to next target (sets targets only; animation moves the arm)."""
        tx, ty = VISUAL_TEST_TARGETS[self._visual_test_index]
        result = self._robot.calculate_ik(tx, ty)
        if isinstance(result, tuple):
            self._robot.target_theta1, self._robot.target_theta2 = result
        else:
            self._robot.target_joint_angles = result
        self._visual_test_index = (self._visual_test_index + 1) % len(VISUAL_TEST_TARGETS)

    def set_robot_target(self, x: float, y: float) -> None:
        """Set robot target to reach (x, y) via IK; motion is driven by simulation."""
        result = self._robot.calculate_ik(x, y)
        if isinstance(result, tuple):
            self._robot.target_theta1, self._robot.target_theta2 = result
        else:
            self._robot.target_joint_angles = result

    def update_robot_visual(self) -> None:
        """Update arm geometry and EE marker in local coords of RobotBase. Works for any DOF."""
        positions = self._robot.forward_kinematics()
        bx, by = positions[0]
        
        # Update all link lines
        for i in range(len(self._link_lines)):
            if i + 1 < len(positions):
                x_start, y_start = positions[i]
                x_end, y_end = positions[i + 1]
                # Convert to local coordinates
                lx_start, ly_start = x_start - bx, y_start - by
                lx_end, ly_end = x_end - bx, y_end - by
                
                self._link_lines[i].setPos(lx_start, ly_start)
                self._link_lines[i].setLine(0, 0, lx_end - lx_start, ly_end - ly_start)
        
        # Update end effector marker (last position)
        if len(positions) > 1:
            x_ee, y_ee = positions[-1]
            lx_ee, ly_ee = x_ee - bx, y_ee - by
            self._ee_marker.setPos(lx_ee, ly_ee)
        
        if self._robot.carrying_part:
            self._ee_marker.setBrush(QBrush(QColor(0, 180, 0)))
            self._ee_marker.setPen(QPen(QColor(0, 140, 0), 2))
        else:
            self._ee_marker.setBrush(QBrush(QColor(80, 80, 80)))
            self._ee_marker.setPen(QPen(QColor(60, 60, 60), 2))