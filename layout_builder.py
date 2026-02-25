# Layout Builder — Customizable workspace element palette and drag-to-place system.

from PyQt6.QtWidgets import (
    QDialog,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QScrollArea,
    QMessageBox,
)
from PyQt6.QtCore import Qt, QSize, pyqtSignal, QMimeData
from PyQt6.QtGui import QColor, QBrush, QPen, QDrag, QPixmap, QPainter


class LayoutElement(QPushButton):
    """Draggable button representing a workspace element template."""

    def __init__(self, element_type: str, label: str, width: float, height: float, color: QColor):
        super().__init__(label)
        self.element_type = element_type
        self.element_width = width
        self.element_height = height
        self.element_color = color
        self.setMinimumHeight(50)
        self.setStyleSheet(f"background-color: {color.name()}; border: 2px solid #333; border-radius: 5px; font-weight: bold;")

    def mousePressEvent(self, event):
        """Start drag on press."""
        if event.button() == Qt.MouseButton.LeftButton:
            mime = QMimeData()
            mime.setText(self.element_type)
            drag = QDrag(self)
            drag.setMimeData(mime)
            
            # Create a preview pixmap for the drag cursor
            pixmap = QPixmap(int(self.element_width), int(self.element_height))
            pixmap.fill(self.element_color)
            painter = QPainter(pixmap)
            painter.setPen(QPen(QColor(0, 0, 0), 2))
            painter.drawRect(0, 0, int(self.element_width) - 1, int(self.element_height) - 1)
            painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, self.element_type[:8])
            painter.end()
            
            drag.setPixmap(pixmap)
            drag.setHotSpot(pixmap.rect().center())
            drag.exec(Qt.DropAction.MoveAction)
        else:
            super().mousePressEvent(event)


class LayoutBuilderPalette(QDialog):
    """
    Floating palette for dragging layout elements onto the workspace.
    
    Signals:
    - element_added: Emitted when user requests to add an element
    """

    element_added = pyqtSignal(str)  # Emits element_type

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Layout Builder — Drag Elements to Scene")
        self.setGeometry(50, 50, 250, 400)
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        # Title
        title = QLabel("Workspace Elements")
        title.setStyleSheet("font-weight: bold; font-size: 12px;")
        layout.addWidget(title)

        # Scroll area for element buttons
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(8)

        # Define element templates
        self.elements = [
            LayoutElement("WORKTABLE", "📦 Worktable", 200, 80, QColor(200, 200, 220)),
            LayoutElement("CONVEYOR", "📦 Conveyor", 300, 40, QColor(120, 80, 40)),
            LayoutElement("CNC", "⚙️ CNC Machine", 160, 120, QColor(70, 130, 180)),
            LayoutElement("HUMAN", "👤 Human Zone", 100, 100, QColor(255, 180, 100)),
        ]

        for elem in self.elements:
            container_layout.addWidget(elem)

        container_layout.addStretch()
        scroll.setWidget(container)
        layout.addWidget(scroll)

        # Info label
        info = QLabel("Drag elements onto the workspace.\nDouble-click to edit size.")
        info.setStyleSheet("font-size: 9px; color: #666; margin-top: 10px;")
        layout.addWidget(info)

        # Reset button
        reset_btn = QPushButton("Reset Layout")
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

    def was_reset_requested(self) -> bool:
        """Check if reset was requested and clear the flag."""
        result = self._reset_requested
        self._reset_requested = False
        return result
