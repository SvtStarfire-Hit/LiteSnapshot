"""单实例：第二次启动时唤醒已运行实例。"""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from .version import APP_ID


class SingleInstance(QObject):
    activated = Signal()

    def __init__(self, name: str = APP_ID, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._name = name
        self._server: QLocalServer | None = None

    def acquire(self) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(self._name)
        if socket.waitForConnected(300):
            socket.write(b"activate")
            socket.waitForBytesWritten(300)
            socket.disconnectFromServer()
            return False

        QLocalServer.removeServer(self._name)
        server = QLocalServer(self)
        if not server.listen(self._name):
            # 竞态：另一个实例刚好先 listen 成功。
            probe = QLocalSocket()
            probe.connectToServer(self._name)
            if probe.waitForConnected(300):
                probe.write(b"activate")
                probe.waitForBytesWritten(300)
                probe.disconnectFromServer()
                return False
            raise RuntimeError(f"无法创建单实例通道：{server.errorString()}")
        server.newConnection.connect(self._on_new_connection)
        self._server = server
        return True

    def _on_new_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            if socket is None:
                continue
            socket.readyRead.connect(lambda s=socket: s.readAll())
            socket.disconnected.connect(socket.deleteLater)
            self.activated.emit()

    def close(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server = None
            QLocalServer.removeServer(self._name)
