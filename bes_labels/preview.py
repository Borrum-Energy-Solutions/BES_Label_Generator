from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QLabel


class Preview(QLabel):
    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setMinimumSize(200, 180)
        self._data = b""

    def display(self, data=b"", message=""):
        self._data = data
        if data:
            self._draw()
        else:
            self.setText(message)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._data:
            self._draw()

    def _draw(self):
        buffer = QBuffer()
        buffer.setData(QByteArray(self._data))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        document = QPdfDocument()
        document.load(buffer)
        page = document.pagePointSize(0)
        if page.isEmpty():
            self.setText("Preview could not render the PDF.")
            return
        room = self.contentsRect().size() - QSize(12, 12)
        scale = min(room.width() / page.width(), room.height() / page.height())
        ratio = self.devicePixelRatioF()
        size = QSize(max(1, round(page.width() * scale * ratio)),
                     max(1, round(page.height() * scale * ratio)))
        rendered = document.render(0, size)
        if rendered.isNull():
            self.setText("Preview could not render the PDF.")
            return
        pixmap = QPixmap(size)
        pixmap.fill(Qt.GlobalColor.white)
        with QPainter(pixmap) as painter:
            painter.drawImage(0, 0, rendered)
        pixmap.setDevicePixelRatio(ratio)
        self.setPixmap(pixmap)
        document.close()
