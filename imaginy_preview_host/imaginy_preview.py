"""Native macOS Python WebView previewer embedding Imaginy 3D World."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shlex
import signal
import stat
import subprocess
import sys
import tempfile

from .server import PreviewHostServer, resolve_embed_url
from .supported_formats import is_previewable_file


class PreviewBridgeApi:
    """JS-callable bridge exposed to the host wrapper inside pywebview."""

    def __init__(self, host_server: PreviewHostServer) -> None:
        self._host_server = host_server
        self._window = None
        self.pending_open_path: Path | None = None

    def attach_window(self, window: object) -> None:
        self._window = window

    def close_window(self) -> None:
        if self._window is not None:
            _destroy_window_safely(self._window)

    def reveal_in_finder(self) -> None:
        snap = self._host_server.snapshot()
        if snap.path and sys.platform == "win32":
            subprocess.Popen(["explorer.exe", "/select," + str(snap.path)])
        elif snap.path and sys.platform.startswith("linux"):
            subprocess.Popen(["xdg-open", str(snap.path.parent)])
        elif snap.path:
            subprocess.Popen(
                ["/usr/bin/open", "-R", str(snap.path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

    def start_bambu_bridge(self) -> dict[str, object]:
        project_dir = _resolve_project_dir()
        if project_dir is None:
            return {
                "ok": False,
                "message": "Could not locate Imaginy project folder containing scripts/bambu-lan-bridge.mjs.",
                "command": "npm run bambu:lan-bridge:watch",
            }
        shell_cmd = _bambu_bridge_shell_command(project_dir)
        ok, message = _launch_bambu_bridge_terminal(project_dir)
        return {"ok": ok, "message": message, "command": shell_cmd}

    def copy_to_clipboard(self, text: str = "", use_bambu_bridge_command: bool = False) -> dict[str, object]:
        payload = str(text or "")
        if use_bambu_bridge_command:
            project_dir = _resolve_project_dir()
            if project_dir is not None:
                payload = _bambu_bridge_shell_command(project_dir)
            elif not payload:
                payload = "npm run bambu:lan-bridge:watch"
        if not payload:
            return {"ok": False, "message": "Nothing to copy."}
        ok, message = _copy_text_to_clipboard(payload)
        return {"ok": ok, "message": message, "copiedText": payload}

    def open_file(self, path: Path) -> None:
        resolved = Path(path).expanduser()
        if not resolved.is_file():
            return
        self._host_server.set_file(resolved)
        if self._window is None:
            self.pending_open_path = resolved
            return
        self._window.set_title(f"{resolved.name} — Imaginy 3D Preview")
        self._window.evaluate_js(
            "window.__imaginyLoadCurrentFile && window.__imaginyLoadCurrentFile();"
        )

    def pick_file(self) -> None:
        if self._window is None:
            return
        import webview

        file_types = (
            "3D & Imaginy Scene Files (*.blend;*.glb;*.gltf;*.obj;*.fbx;*.dae;*.usdz;*.stl;*.3mf;*.ply;*.spz;*.splat;*.ksplat;*.sog;*.gcode;*.gco;*.zip;*.json)",
            "All Files (*.*)",
        )
        selection = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=file_types,
        )
        if not selection:
            return
        self.open_file(Path(selection[0]))


def _activate_macos_window() -> None:
    if sys.platform != "darwin":
        return
    try:
        import AppKit

        AppKit.NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
    except Exception:
        pass


def _destroy_window_safely(window: object) -> None:
    if sys.platform == "darwin":
        try:
            from PyObjCTools import AppHelper

            AppHelper.callAfter(window.destroy)
            return
        except Exception:
            pass
    try:
        window.destroy()
    except Exception:
        pass


def _resolve_fallback_static_dir() -> Path | None:
    env_dir = os.environ.get("IMAGINY_STATIC_DIR")
    if env_dir:
        candidate = Path(env_dir).expanduser()
        if (candidate / "3dworld" / "embed" / "preview.html").is_file():
            return candidate
    marker = Path(__file__).resolve().parent / "default_static_dir.txt"
    if marker.is_file():
        try:
            text = marker.read_text(encoding="utf-8").strip()
        except OSError:
            return None
        if text:
            candidate = Path(text).expanduser()
            if (candidate / "3dworld" / "embed" / "preview.html").is_file():
                return candidate
    return None


def _resolve_project_dir() -> Path | None:
    candidates: list[Path] = []
    env_dir = os.environ.get("IMAGINY_PROJECT_DIR")
    if env_dir:
        candidates.append(Path(env_dir).expanduser())
    static_dir = _resolve_fallback_static_dir()
    if static_dir is not None:
        candidates.append(static_dir.parent)
    resolved_file = Path(__file__).resolve()
    if len(resolved_file.parents) > 2:
        candidates.append(resolved_file.parents[2])
    for candidate in candidates:
        if (candidate / "scripts" / "bambu-lan-bridge.mjs").is_file():
            return candidate
    return None


def _bambu_bridge_shell_command(project_dir: Path) -> str:
    return f"cd {shlex.quote(str(project_dir))} && npm run bambu:lan-bridge:watch"


def _copy_text_to_clipboard(text: str) -> tuple[bool, str]:
    if sys.platform == "darwin":
        try:
            res = subprocess.run(
                ["/usr/bin/pbcopy"],
                input=text,
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=4,
                check=False,
            )
            if res.returncode == 0:
                return True, "Copied command to clipboard."
            return False, (res.stderr or "pbcopy failed").strip()
        except Exception as exc:
            return False, f"Could not copy to clipboard: {exc}"
    return False, "Native clipboard copy is only supported on macOS."


def _launch_bambu_bridge_terminal(project_dir: Path) -> tuple[bool, str]:
    shell_cmd = _bambu_bridge_shell_command(project_dir)
    if sys.platform == "darwin":
        escaped = shell_cmd.replace("\\", "\\\\").replace('"', '\\"')
        applescript = (
            'tell application "Terminal"\n'
            "  activate\n"
            f'  do script "{escaped}"\n'
            "end tell"
        )
        try:
            res = subprocess.run(
                ["/usr/bin/osascript", "-e", applescript],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                timeout=8,
                check=False,
            )
            if res.returncode == 0:
                return True, "Opened Terminal to start Bambu LAN bridge…"
        except Exception:
            pass
        try:
            script_path = Path(tempfile.gettempdir()) / "imaginy-start-bambu-bridge.command"
            script_path.write_text(
                f"#!/usr/bin/env zsh\n{shell_cmd}\n",
                encoding="utf-8",
            )
            script_path.chmod(script_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            subprocess.Popen(
                ["/usr/bin/open", "-a", "Terminal", str(script_path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True, "Opened Terminal to start Bambu LAN bridge…"
        except Exception as exc:
            return False, f"Could not launch Terminal: {exc}"
    try:
        subprocess.Popen(
            ["npm", "run", "bambu:lan-bridge:watch"],
            cwd=str(project_dir),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True, "Started Bambu LAN bridge…"
    except Exception as exc:
        return False, f"Could not start Bambu LAN bridge: {exc}"


def _install_macos_open_file_handler(api: PreviewBridgeApi) -> None:
    """Allow dragging files onto the .app icon or using Finder 'Open With'."""
    if sys.platform != "darwin":
        return
    try:
        from webview.platforms.cocoa import BrowserView

        def application_openFile_(self, _app, filename):  # noqa: N802
            if filename:
                api.open_file(Path(str(filename)))
            return True

        def application_openFiles_(self, _app, filenames):  # noqa: N802
            if filenames:
                api.open_file(Path(str(filenames[0])))

        BrowserView.AppDelegate.application_openFile_ = application_openFile_
        BrowserView.AppDelegate.application_openFiles_ = application_openFiles_
    except Exception:
        pass


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    filtered = [arg for arg in raw_argv if not arg.startswith("-psn_")]

    parser = argparse.ArgumentParser(
        description="Preview 3D files (.blend, .glb, .obj, .fbx, .stl, .3mf, ...) and Imaginy .json scenes inside a WebView iframe."
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="Path to a 3D model or Imaginy .json scene file to preview.",
    )
    parser.add_argument(
        "--fd",
        type=int,
        default=None,
        help="Inherited open read-only file descriptor to stream instead of reopening the path.",
    )
    parser.add_argument(
        "--filename",
        default=None,
        help="Display filename (and extension) when streaming via --fd.",
    )
    parser.add_argument(
        "--source-path",
        type=Path,
        default=None,
        help="Original file path for Reveal in Finder when streaming via --fd.",
    )
    parser.add_argument(
        "--url",
        default=os.environ.get("IMAGINY_PREVIEW_URL") or None,
        help="Override the Imaginy /3dworld/embed/preview URL.",
    )
    parser.add_argument(
        "--remote",
        action="store_true",
        help="Use the production hosted Imaginy viewer instead of local static/dev.",
    )
    parser.add_argument(
        "--dev",
        action="store_true",
        help="Prefer local Next.js dev server on 127.0.0.1:3000 over built static out/.",
    )
    parser.add_argument(
        "--static-dir",
        type=Path,
        default=None,
        help="Serve a Next.js static export (`out/`) directory on localhost.",
    )
    parser.add_argument(
        "--controls",
        dest="controls",
        action="store_true",
        default=True,
        help="Show Imaginy embed controls (default).",
    )
    parser.add_argument(
        "--no-controls",
        dest="controls",
        action="store_false",
        help="Hide Imaginy embed controls.",
    )
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--height", type=int, default=680)
    parser.add_argument("--title", default=None)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit 0 if the file is supported by Imaginy 3D Preview, else 1.",
    )
    return parser.parse_args(filtered)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    target_path = Path(args.file).expanduser() if args.file else None
    source_path = args.source_path.expanduser() if args.source_path else target_path

    if args.check:
        if target_path is None:
            return 1
        return 0 if is_previewable_file(target_path) else 1

    if args.fd is None and target_path is not None and not target_path.is_file():
        print(f"File not found: {target_path}", file=sys.stderr)
        return 2

    try:
        import webview
    except ImportError:
        print(
            "pywebview is required. Install with: pip install -r requirements.txt",
            file=sys.stderr,
        )
        return 3

    embed_url, static_server = resolve_embed_url(
        explicit_url=args.url,
        remote=args.remote,
        prefer_dev=args.dev,
        static_dir=args.static_dir,
        fallback_static_dir=_resolve_fallback_static_dir(),
        controls=args.controls,
    )
    display_name = args.filename or (source_path.name if source_path is not None else "")
    host_server = PreviewHostServer(
        embed_url=embed_url,
        file_path=source_path,
        file_fd=args.fd,
        file_name=display_name or None,
    )
    api = PreviewBridgeApi(host_server)
    _install_macos_open_file_handler(api)

    title = args.title or (
        f"{display_name} — Imaginy 3D Preview"
        if display_name
        else "Imaginy 3D Preview"
    )
    window = webview.create_window(
        title,
        host_server.url,
        js_api=api,
        width=args.width,
        height=args.height,
        min_size=(480, 360),
        background_color="#111620",
    )
    api.attach_window(window)
    window.events.shown += _activate_macos_window
    if api.pending_open_path is not None:
        api.open_file(api.pending_open_path)

    def _shutdown(_signum=None, _frame=None) -> None:
        _destroy_window_safely(window)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    try:
        webview.start()
    finally:
        host_server.stop()
        if static_server is not None:
            static_server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
