"""Run from the repository root on the target OS."""
import subprocess
import sys

name = 'Imaginy 3D Preview'
options = ['--collect-data', 'webview', '--collect-binaries', 'webview', '--hidden-import', 'webview.platforms.edgechromium']
if sys.platform == "darwin":
    options += ["--hidden-import", "webview.platforms.cocoa"]
elif sys.platform.startswith("linux"):
    options += ["--hidden-import", "webview.platforms.qt", "--hidden-import", "PyQt6.QtWebEngineWidgets",
                "--hidden-import", "PyQt6.QtWebChannel"]

options += ["--icon", "icon.png"] if sys.platform in ("win32", "darwin") else []
if sys.platform == "darwin":
    options += [ "--osx-bundle-identifier", "ai.imaginy.preview"]
subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed",
                "--name", name, *options, "preview.py"], check=True)
