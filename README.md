# Imaginy 3D Preview

Open a local model in a standalone preview window, or preview it inside File Cleaner. The standalone app and File Cleaner use the same Python preview host. It serves the selected file on loopback and passes its contents to the configured Imaginy web renderer.

## Install

Download the installer for your platform from [Releases](https://github.com/nweissberg/imaginy-3d-preview/releases). Windows uses a per-user x64 setup executable and the Microsoft Edge WebView2 runtime. On Apple silicon, open the macOS package and launch the app from Applications. On Ubuntu 24.04 amd64, install the downloaded package with `sudo apt install ./imaginy-3d-preview-ubuntu24-amd64.deb` and launch it from the application menu. The first builds are unsigned by a publisher.

## Use with File Cleaner

Install [File Cleaner](https://github.com/nweissberg/file-cleaner). Its installer includes the compatible preview host. Select an OBJ, STL or GLB in the file explorer and press **Space**. In the standalone viewer, use **Open** to choose the same file. Each app can run independently.

The default renderer loads from `my-works-3d.web.app` and needs internet access. For offline rendering, point `IMAGINY_STATIC_DIR` at an Imaginy web export containing `3dworld/embed/preview.html` and its matching assets. Both apps read that setting on launch.

## Run from source

Use Python 3.12 in a virtual environment. From this repository run:

```sh
python -m pip install ".[desktop]"
python preview.py path/to/model.glb
python -m unittest -v test_imaginy_preview
```

The core install (`python -m pip install .`) supplies the shared host without the desktop GUI dependencies. The desktop installer workflow builds on each target OS, then publishes the three packages and their SHA-256 checksums together.
