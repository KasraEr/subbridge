# PyInstaller spec - build with:  pyinstaller packaging/subbridge.spec --noconfirm
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_dynamic_libs

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT / "src"))
from subbridge import __version__  # noqa: E402

datas = [(str(ROOT / "src/subbridge/resources"), "subbridge/resources")]
binaries = []
hidden = ["keyring.backends.Windows", "keyring.backends.macOS", "keyring.backends.SecretService"]

for pkg in ("faster_whisper", "ctranslate2", "onnxruntime", "av", "tokenizers"):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hidden += h

a = Analysis([str(ROOT / "packaging/launch.py")], pathex=[str(ROOT / "src")], binaries=binaries, datas=datas,
             hiddenimports=hidden, excludes=["tkinter", "matplotlib", "IPython", "scipy", "pandas", "PIL", "pytest", "pkg_resources", "setuptools", "PySide6.QtWebEngineCore",
                                             "PySide6.Qt3DCore", "PySide6.QtQuick", "PySide6.QtQml"],
             noarchive=False)
pyz = PYZ(a.pure)

icon = str(ROOT / "packaging/windows/icon.ico")
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SubBridge", console=False, icon=icon,
          upx=False, target_arch=None)
coll = COLLECT(exe, a.binaries, a.datas, name="SubBridge", upx=False)

