# Identity Theft - GNU GPL v3; see LICENSE and NOTICE.
"""Windows desktop entry point: embedded UI and in-process save engine, without a web server."""
import os
import sys
import traceback
from pathlib import Path


BASE = Path(getattr(sys, "_MEIPASS", None) or Path(__file__).resolve().parent.parent)
for _path in (BASE / "engine", BASE / "engine" / "workers", BASE / "vendor"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

os.environ["SAVEGARAGE_DESKTOP"] = "1"

import startup_console  # noqa: E402

startup_console.start(BASE)

from PySide6.QtCore import (  # noqa: E402
    QByteArray,
    QBuffer,
    QObject,
    QRunnable,
    QThread,
    QThreadPool,
    QUrl,
    Qt,
    Signal,
    Slot,
    QIODevice,
)
from PySide6.QtGui import QAction, QDesktopServices, QIcon  # noqa: E402
from PySide6.QtWebEngineCore import (  # noqa: E402
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineUrlRequestJob,
    QWebEngineUrlScheme,
    QWebEngineUrlSchemeHandler,
)
from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
)

from embedded import dispatch, encode_api_response, encode_html_response  # noqa: E402


SCHEME = "identitytheft"
APP_URL = QUrl("identitytheft://app/")


def register_scheme():
    scheme = QWebEngineUrlScheme(QByteArray(SCHEME.encode("ascii")))
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    scheme.setFlags(
        QWebEngineUrlScheme.Flag.SecureScheme
        | QWebEngineUrlScheme.Flag.CorsEnabled
        | QWebEngineUrlScheme.Flag.FetchApiAllowed
    )
    QWebEngineUrlScheme.registerScheme(scheme)


class _Signals(QObject):
    finished = Signal(object, object, object)


class _Request(QRunnable):
    def __init__(self, signals, engine, job, method, target, body, headers):
        super().__init__()
        self.signals = signals
        self.engine = engine
        self.job = job
        self.method = method
        self.target = target
        self.body = body
        self.headers = headers

    @Slot()
    def run(self):
        try:
            response = dispatch(
                self.engine.H,
                self.method,
                self.target,
                body=self.body,
                headers=self.headers,
                port=self.engine.PORT,
                token=self.engine.TOKEN,
            )
        except Exception as error:
            traceback.print_exc()
            from embedded import Response

            response = Response(
                500,
                (("Content-Type", "application/json; charset=utf-8"),),
                ('{"error":"internal","detail":"%s"}' % type(error).__name__).encode("utf-8"),
            )
        self.signals.finished.emit(self, self.job, response)


class _DesktopSchemeHandler(QWebEngineUrlSchemeHandler):
    def __init__(self, engine, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(4)
        self._workers = set()
        self._buffers = set()

    def requestStarted(self, job):
        url = job.requestUrl()
        if url.host() != "app":
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        method = bytes(job.requestMethod()).decode("ascii", "replace").upper()
        path = url.path(QUrl.ComponentFormattingOption.FullyEncoded) or "/"
        query = url.query(QUrl.ComponentFormattingOption.FullyEncoded)
        target = path + (("?" + query) if query else "")
        body_device = job.requestBody()
        body = b""
        if method == "POST" and body_device is not None:
            if not body_device.isOpen():
                body_device.open(QIODevice.OpenModeFlag.ReadOnly)
            body = bytes(body_device.readAll())
        headers = {}
        for key, value in job.requestHeaders().items():
            headers[bytes(key).decode("ascii", "replace")] = bytes(value).decode("iso-8859-1", "replace")

        signals = _Signals(self)
        worker = _Request(signals, self.engine, job, method, target, body, headers)
        self._workers.add(worker)
        signals.finished.connect(self._finish_request)
        self.pool.start(worker)

    @Slot(object, object, object)
    def _finish_request(self, worker, job, response):
        self._workers.discard(worker)
        try:
            target = worker.target.split("?", 1)[0]
            if target.startswith("/api/"):
                body = encode_api_response(response)
            else:
                body = encode_html_response(response)
            content_type = next(
                (value for name, value in response.headers if name.lower() == "content-type"),
                "application/octet-stream",
            )
            device = QBuffer(job)
            device.setData(QByteArray(body))
            device.open(QBuffer.OpenModeFlag.ReadOnly)
            self._buffers.add(device)
            device.destroyed.connect(lambda: self._buffers.discard(device))
            job.reply(QByteArray(content_type.encode("iso-8859-1")), device)
        except RuntimeError:
            # Qt deletes a request job when the page cancels its request.
            return


class _Page(QWebEnginePage):
    def acceptNavigationRequest(self, url, navigation_type, is_main_frame):
        if url.scheme() == SCHEME and url.host() == "app":
            return True
        if url.scheme() in ("https", "http", "mailto"):
            QDesktopServices.openUrl(url)
        return False


class _EngineBootstrap(QObject):
    ready = Signal(object)
    failed = Signal(str)

    @Slot()
    def start(self):
        try:
            import app as engine

            engine.main(embedded=True)
            keys_ready = engine.xbox_keys() is not None
            startup_console.status(
                "keys",
                "READY" if keys_ready else "OPTIONAL",
                "Configured" if keys_ready else "Not configured; Xbox imports stay optional",
            )
            self.ready.emit(engine)
        except Exception:
            self.failed.emit(traceback.format_exc())


class IdentityTheftWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.engine = None
        self.scheme_handler = None
        self.thread = None
        self.bootstrap = None
        self._cleanup_done = False
        self._close_after_start = False
        self.setWindowTitle("Identity Theft")
        self.resize(1280, 820)

        self.pages = QStackedWidget(self)
        self.loading = QLabel("Starting Identity Theft…")
        self.loading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.loading.setStyleSheet(
            "background:#101116;color:#f5f2fb;font:20px 'Segoe UI';"
        )
        self.view = QWebEngineView(self)
        self.view.setPage(_Page(self.view))
        self.view.loadFinished.connect(self._page_loaded)
        self.pages.addWidget(self.loading)
        self.pages.addWidget(self.view)
        self.setCentralWidget(self.pages)
        self._make_menus()

    def _make_menus(self):
        file_menu = self.menuBar().addMenu("&File")
        exit_action = QAction("E&xit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        setup_menu = self.menuBar().addMenu("&Setup")
        setup_action = QAction("Refresh setup status", self)
        setup_action.triggered.connect(self._reload)
        setup_menu.addAction(setup_action)

        view_menu = self.menuBar().addMenu("&View")
        reload_action = QAction("&Reload", self)
        reload_action.setShortcut("Ctrl+R")
        reload_action.triggered.connect(self._reload)
        view_menu.addAction(reload_action)
        zoom_in = QAction("Zoom &in", self)
        zoom_in.setShortcut("Ctrl++")
        zoom_in.triggered.connect(lambda: self.view.setZoomFactor(self.view.zoomFactor() + 0.1))
        view_menu.addAction(zoom_in)
        zoom_out = QAction("Zoom &out", self)
        zoom_out.setShortcut("Ctrl+-")
        zoom_out.triggered.connect(lambda: self.view.setZoomFactor(max(0.5, self.view.zoomFactor() - 0.1)))
        view_menu.addAction(zoom_out)

        help_menu = self.menuBar().addMenu("&Help")
        about_action = QAction("&About Identity Theft", self)
        about_action.triggered.connect(
            lambda: QMessageBox.about(self, "About Identity Theft", "Identity Theft desktop editor")
        )
        help_menu.addAction(about_action)

    def start_engine(self):
        self.thread = QThread(self)
        self.bootstrap = _EngineBootstrap()
        self.bootstrap.moveToThread(self.thread)
        self.thread.started.connect(self.bootstrap.start)
        self.bootstrap.ready.connect(self._engine_ready)
        self.bootstrap.failed.connect(self._engine_failed)
        self.bootstrap.ready.connect(self.thread.quit)
        self.bootstrap.failed.connect(self.thread.quit)
        self.thread.finished.connect(self.bootstrap.deleteLater)
        self.thread.finished.connect(self._bootstrap_finished)
        self.thread.start()

    @Slot(object)
    def _engine_ready(self, engine):
        self.engine = engine
        if self._close_after_start:
            return
        profile = QWebEngineProfile.defaultProfile()
        profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
        profile.downloadRequested.connect(self._download_requested)
        self.scheme_handler = _DesktopSchemeHandler(engine, profile)
        profile.installUrlSchemeHandler(QByteArray(SCHEME.encode("ascii")), self.scheme_handler)
        self.pages.setCurrentWidget(self.view)
        self.view.load(APP_URL)
        self.setWindowTitle("Identity Theft %s" % engine.VERSION)

    @Slot(object)
    def _download_requested(self, download):
        suggested = Path(download.downloadFileName()).name or "download"
        destination, _ = QFileDialog.getSaveFileName(
            self,
            "Save file",
            str(Path.home() / suggested),
        )
        if not destination:
            download.cancel()
            return
        path = Path(destination)
        download.setDownloadDirectory(str(path.parent))
        download.setDownloadFileName(path.name)
        download.accept()

    @Slot(str)
    def _engine_failed(self, details):
        sys.stderr.write(details)
        sys.stderr.flush()
        self.loading.setText("Identity Theft could not start.\n\n" + details[-1800:])

    @Slot(bool)
    def _page_loaded(self, loaded):
        startup_console.status(
            "window",
            "READY" if loaded else "CHECK",
            "Desktop window is ready" if loaded else "The editor page could not load",
        )

    def _reload(self):
        if self.engine is not None:
            self.view.reload()

    @Slot()
    def _bootstrap_finished(self):
        if self._close_after_start:
            self.close()

    def closeEvent(self, event):
        if self.engine is None and self.thread is not None and self.thread.isRunning():
            self._close_after_start = True
            event.ignore()
            return
        if self.engine is not None and not self._cleanup_done:
            self._cleanup_done = True
            self.engine.kill_proc()
            self.engine.cleanup_session_pairings()
            self.engine.awake_off()
        event.accept()


def main():
    if getattr(sys, "frozen", False):
        import bootstrap

        bootstrap.run(str(BASE))
    register_scheme()
    application = QApplication(sys.argv)
    application.setApplicationName("Identity Theft")
    icon = BASE / "assets" / "icon.ico"
    if icon.is_file():
        application.setWindowIcon(QIcon(str(icon)))
    window = IdentityTheftWindow()
    window.showMaximized()
    window.start_engine()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
