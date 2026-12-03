"""Text that updates without changing the surrounding layout geometry."""
from PySide6.QtCore import Qt,QSize
from PySide6.QtWidgets import QLabel,QSizePolicy


class StableText(QLabel):
    """One fixed-height row; long messages remain available in the tooltip."""
    def __init__(self,text='',parent=None,vertical_padding=4):
        super().__init__('',parent)
        self._full_text='';self._vertical_padding=vertical_padding
        self.setWordWrap(False);self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
        self.setFixedHeight(self.fontMetrics().lineSpacing()+vertical_padding)
        self.setText(text)

    def setText(self,text):
        text=str(text)
        if text==self._full_text:return
        self._full_text=text;self.setToolTip(text);self._render_text()

    def text(self):return self._full_text

    def sizeHint(self):return QSize(120,self.height())
    def minimumSizeHint(self):return QSize(0,self.height())
    def hasHeightForWidth(self):return False

    def resizeEvent(self,event):
        super().resizeEvent(event);self._render_text()

    def _render_text(self):
        width=max(0,self.contentsRect().width()-2*self.margin()-4)
        visible=self.fontMetrics().elidedText(self._full_text.replace('\n',' '),Qt.TextElideMode.ElideRight,width)
        if super().text()!=visible:super().setText(visible)
