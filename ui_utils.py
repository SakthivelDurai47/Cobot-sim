from PyQt6.QtWidgets import QPushButton, QWidget, QGraphicsOpacityEffect
from PyQt6.QtCore import QEvent, QPropertyAnimation, QEasingCurve


def apply_global_style(app):
    """Apply a dark/futuristic stylesheet to the QApplication instance."""
    dark = "#121212"
    accent = "#00ffff"  # cyan neon accent
    app.setStyleSheet(f"""
        QMainWindow {{ background-color: {dark}; }}
        QWidget {{ background-color: {dark}; color: #EEE; font-family: 'Segoe UI', Roboto, Helvetica, Arial; }}
        QPushButton {{
            background-color: #1e1e1e;
            color: #EEE;
            border: 1px solid #444;
            border-radius: 4px;
            padding: 4px 8px;
        }}
        QPushButton:hover {{ background-color: #333; }}
        QPushButton:pressed {{ background-color: #555; }}
        QLabel {{ color: #EEE; }}
        QTabWidget::pane {{ border: 1px solid #444; }}
        QTabBar::tab {{ background: #1e1e1e; padding: 6px; border: 1px solid #444; border-bottom: none; }}
        QTabBar::tab:selected {{ background: #333; color: %s; }}
        QScrollArea {{ background: %s; }}
        QComboBox, QSpinBox, QDoubleSpinBox {{
            background: #1e1e1e;
            border: 1px solid #444;
            color: #EEE;
        }}
        QTableWidget {{
            background: #1e1e1e;
            gridline-color: #444;
            color: #EEE;
        }}
        QHeaderView::section {{
            background: #1e1e1e;
            color: #EEE;
            border: 1px solid #444;
        }}
        QScrollBar:vertical {{
            background: #2a2a2a;
            width: 12px;
            margin: 0px;
        }}
        QScrollBar::handle:vertical {{ background: #444; border-radius: 6px; }}
        QScrollBar::handle:vertical:hover {{ background: #555; }}
    """ % (accent, dark))


class AnimatedButton(QPushButton):
    """Button with a subtle hover/press animation (opacity fade) for modern look."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # enable opacity effect
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._hover_anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._hover_anim.setDuration(150)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutQuad)
        self._hover_anim.setStartValue(1.0)
        self._hover_anim.setEndValue(0.75)
        # capture enter/leave events
        self.installEventFilter(self)

    def eventFilter(self, obj, event):
        if obj is self:
            if event.type() == QEvent.Type.Enter:
                self._hover_anim.setDirection(QPropertyAnimation.Direction.Forward)
                self._hover_anim.start()
            elif event.type() == QEvent.Type.Leave:
                self._hover_anim.setDirection(QPropertyAnimation.Direction.Backward)
                self._hover_anim.start()
        return super().eventFilter(obj, event)
