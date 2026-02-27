# Layout Builder — Customizable workspace element palette with click-to-add system.

from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QScrollArea,
    QMessageBox,
)
from PyQt6.QtCore import Qt, QSize, pyqtSignal, QMimeData, QPoint
from PyQt6.QtGui import QColor, QDrag, QPixmap, QPainter, QPen
from ui_utils import AnimatedButton


class LayoutElement(QPushButton):
    """Click-to-add button representing a workspace element template."""

    # Signal: emitted when button is clicked with element_type as argument
    clicked_with_type = pyqtSignal(str)

    def __init__(self, element_type: str, label: str, width: float, height: float, color: QColor):
        super().__init__(label)
        self.element_type = element_type
        self.element_width = width
        self.element_height = height
        self.element_color = color
        self.setMinimumHeight(50)
        self.setStyleSheet(f"background-color: {color.name()}; border: 2px solid #333; border-radius: 5px; font-weight: bold;")
        # Connect button clicked signal to emit our custom signal
        self.clicked.connect(lambda: self.clicked_with_type.emit(self.element_type))
        self._press_pos: QPoint | None = None

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        """Support drag-to-place into the main workspace."""
        if (event.buttons() & Qt.MouseButton.LeftButton) and self._press_pos is not None:
            if (event.pos() - self._press_pos).manhattanLength() < QApplication.startDragDistance():
                return

            mime = QMimeData()
            mime.setText(self.element_type)

            drag = QDrag(self)
            drag.setMimeData(mime)

            pixmap = QPixmap(int(self.element_width), int(self.element_height))
            pixmap.fill(self.element_color)
            painter = QPainter(pixmap)
            painter.setPen(QPen(QColor(0, 0, 0), 2))
            painter.drawRect(0, 0, int(self.element_width) - 1, int(self.element_height) - 1)
            painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, self.element_type[:8])
            painter.end()

            drag.setPixmap(pixmap)
            drag.setHotSpot(pixmap.rect().center())
            drag.exec(Qt.DropAction.CopyAction)
            self._press_pos = None
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._press_pos = None
        super().mouseReleaseEvent(event)


class LayoutBuilderPalette(QDialog):
    """
    Floating palette for adding layout elements to the workspace via click-to-add.
    
    Signals:
    - element_requested: Emitted when user clicks to add an element
    """

    element_requested = pyqtSignal(str)  # Emits element_type (click-to-place mode)
    reset_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Layout Builder — Click to Add Elements")
        self.setGeometry(50, 50, 250, 400)
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setModal(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        # Title
        title = QLabel("Workspace Elements")
        title.setStyleSheet("font-weight: bold; font-size: 12px; color: #EEE;")
        layout.addWidget(title)

        # Scroll area for element buttons
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(8)

        # Define element templates (HUMAN zone managed separately in simulation)
        self.elements = [
            LayoutElement("WORKTABLE", "📦 Worktable", 200, 80, QColor(200, 200, 220)),
            LayoutElement("CONVEYOR", "📦 Conveyor", 300, 40, QColor(120, 80, 40)),
            LayoutElement("CNC", "⚙️ CNC Machine", 160, 120, QColor(70, 130, 180)),
        ]

        for elem in self.elements:
            # Connect each element's click signal to forward to parent
            elem.clicked_with_type.connect(lambda elem_type: self.element_requested.emit(elem_type))
            container_layout.addWidget(elem)

        container_layout.addStretch()
        scroll.setWidget(container)
        layout.addWidget(scroll)

        # Info label
        info = QLabel(
            "Drag onto the workspace to place.\n"
            "Or click a button, then click in the workspace to place.\n"
            "Double-click placed items to resize."
        )
        info.setStyleSheet("color: #CCC; font-size: 11px;")

        # Reset button
        reset_btn = AnimatedButton("Reset Layout")
        reset_btn.clicked.connect(self._on_reset_requested)
        layout.addWidget(reset_btn)

        self._reset_requested = False

    def _on_reset_requested(self) -> None:
        """Mark that a reset was requested."""
        reply = QMessageBox.question(
            self,
            "Clear Layout",
            "Remove all elements from the workspace?",
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Ok:
            self._reset_requested = True
            self.reset_requested.emit()

    def was_reset_requested(self) -> bool:
        """Check if reset was requested and clear the flag."""
        result = self._reset_requested
        self._reset_requested = False
        return result
