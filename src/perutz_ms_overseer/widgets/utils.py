from PySide6.QtGui import QColor, QPainter, QPixmap


def create_colored_pixmap(icon_path: str, rgb_color: tuple[int, int, int]) -> QPixmap:
    """Create a colored pixmap from an icon path."""
    pixmap = QPixmap(icon_path)

    painter = QPainter(pixmap)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(pixmap.rect(), QColor(*rgb_color))
    painter.end()

    return pixmap
