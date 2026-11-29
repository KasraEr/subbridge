import sys


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("cli", "--cli"):
        from .cli import main as cli_main
        sys.argv.pop(1)
        return cli_main()
    from . import crashlog
    crashed = crashlog.install()
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    crashlog.install_qt()

    from . import APP_NAME
    from .gui.main_window import MainWindow
    from .i18n import set_lang
    from .settings import Settings

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    from PySide6.QtGui import QIcon
    from .paths import resource
    app.setWindowIcon(QIcon(str(resource('icon.png'))))
    from PySide6.QtGui import QFontDatabase
    from .fonts import bundled_fonts
    for f in bundled_fonts():
        QFontDatabase.addApplicationFont(str(f))
    s = Settings.load()
    set_lang(s.ui_lang)
    if s.ui_lang == "fa":
        app.setLayoutDirection(Qt.RightToLeft)
    w = MainWindow(s)
    w.show()
    if crashed:
        w.report_last_crash()
    rc = app.exec()
    crashlog.closed_normally()
    return rc


if __name__ == "__main__":
    sys.exit(main())
