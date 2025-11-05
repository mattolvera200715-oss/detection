from PyQt5.QtCore import Qt, QTimer, QRectF
from PyQt5.QtGui import QColor, QPainter, QPen, QBrush, QLinearGradient, QFont
from PyQt5.QtWidgets import QApplication, QWidget


class TransparentOverlay(QWidget):
    def __init__(self):
        super().__init__()
        self.boxes = []
        self.pov_radius = 0  # pixels, 0 = disabled
        self.low_cpu = False

        # Set window properties
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

        # Make fullscreen
        screen = QApplication.primaryScreen().geometry()
        self.setGeometry(screen)

        # Update timer for repainting (60 FPS by default)
        self.timer = QTimer()
        self.timer.timeout.connect(self.update)
        self.timer.start(16)  # default 60 FPS

    def update_boxes(self, boxes):
        """Update the list of boxes to draw."""
        self.boxes = boxes

    def set_low_cpu(self, enabled: bool):
        self.low_cpu = bool(enabled)
        # Lower refresh rate on low CPU mode
        self.timer.stop()
        self.timer.start(33 if self.low_cpu else 16)

    def update_pov(self, radius_px: int):
        """Update POV circle radius in pixels (0 disables circle)."""
        self.pov_radius = max(0, int(radius_px))

    def paintEvent(self, event):
        """Draw the boxes on the overlay with professional styling."""
        painter = QPainter(self)
        if not self.low_cpu:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.setRenderHint(QPainter.HighQualityAntialiasing)
        else:
            painter.setRenderHint(QPainter.Antialiasing, False)
            painter.setRenderHint(QPainter.SmoothPixmapTransform, False)

        # Draw POV red circle if set
        if self.pov_radius and self.pov_radius > 0:
            center_x = self.width() // 2
            center_y = self.height() // 2
            pen = QPen(QColor(255, 60, 60, 200), 2, Qt.SolidLine)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(center_x - self.pov_radius, center_y - self.pov_radius,
                                self.pov_radius * 2, self.pov_radius * 2)

        # Draw each box with enhanced professional styling
        for i, (x1, y1, x2, y2) in enumerate(self.boxes):
            w = x2 - x1
            h = y2 - y1
            
            # Subtle outer glow effect - optimized for performance
            glow_layers = 1 if self.low_cpu else 2
            for offset in range(glow_layers, 0, -1):
                alpha = 25 - (offset * 10)
                glow_pen = QPen(QColor(0, 212, 255, alpha), offset * 2.0)
                painter.setPen(glow_pen)
                painter.drawRoundedRect(x1 - offset, y1 - offset, 
                                       w + offset * 2, h + offset * 2, 5, 5)
            
            # Main box with premium gradient border
            gradient = QLinearGradient(x1, y1, x1, y2)
            gradient.setColorAt(0, QColor(0, 255, 255, 240))  # Brighter cyan
            gradient.setColorAt(0.5, QColor(0, 212, 255, 220))
            gradient.setColorAt(1, QColor(0, 150, 255, 200))
            
            pen = QPen(QBrush(gradient), 2.5, Qt.SolidLine)  # Slightly thinner for elegance
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            painter.drawRoundedRect(x1, y1, w, h, 5, 5)
            
            # Professional corner accents with glow
            accent_len = min(w, h) // 5
            accent_pen = QPen(QColor(0, 255, 255, 240), 2.5, Qt.SolidLine)
            accent_pen.setCapStyle(Qt.RoundCap)
            painter.setPen(accent_pen)
            
            # Top-left corner with glow
            painter.drawLine(x1, y1 + accent_len, x1, y1)
            painter.drawLine(x1, y1, x1 + accent_len, y1)
            
            # Top-right corner
            painter.drawLine(x2 - accent_len, y1, x2, y1)
            painter.drawLine(x2, y1, x2, y1 + accent_len)
            
            # Bottom-left corner
            painter.drawLine(x1, y2 - accent_len, x1, y2)
            painter.drawLine(x1, y2, x1 + accent_len, y2)
            
            # Bottom-right corner
            painter.drawLine(x2 - accent_len, y2, x2, y2)
            painter.drawLine(x2, y2, x2, y2 - accent_len)
            
            # Professional center crosshair with dot
            center_x = (x1 + x2) // 2
            center_y = (y1 + y2) // 2
            cross_size = 6
            
            # Crosshair with glow
            crosshair_pen = QPen(QColor(255, 60, 60, 240), 2.5, Qt.SolidLine)
            crosshair_pen.setCapStyle(Qt.RoundCap)
            painter.setPen(crosshair_pen)
            painter.drawLine(center_x - cross_size, center_y, 
                           center_x + cross_size, center_y)
            painter.drawLine(center_x, center_y - cross_size, 
                           center_x, center_y + cross_size)
            
            # Center dot
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(QColor(255, 80, 80, 220)))
            painter.drawEllipse(center_x - 2, center_y - 2, 4, 4)
            
            # Professional target number label with gradient
            if i < 9:  # Only show number for first 9 targets
                painter.setFont(QFont("Segoe UI", 9, QFont.Bold))
                
                # Gradient background for label
                label_gradient = QLinearGradient(x1, y1 - 24, x1, y1 - 4)
                label_gradient.setColorAt(0, QColor(0, 255, 255, 200))
                label_gradient.setColorAt(1, QColor(0, 180, 255, 180))
                
                painter.setPen(QPen(QColor(0, 200, 255, 150), 1.5))
                painter.setBrush(QBrush(label_gradient))
                label_rect = QRectF(x1 - 2, y1 - 24, 22, 20)
                painter.drawRoundedRect(label_rect, 4, 4)
                
                # White text with subtle shadow
                painter.setPen(QPen(QColor(255, 255, 255, 255)))
                painter.drawText(label_rect, Qt.AlignCenter, str(i + 1))
