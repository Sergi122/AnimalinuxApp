#!/usr/bin/env bash
# Paso 1: construye build/win-dist/AnimaWin (PyInstaller). Ejecutar en una consola
# "MSYS2 UCRT64" con GTK4 + PyGObject instalados (ver packaging/windows/README.md).
#
# Todo lo que la app usa va DENTRO del instalador (el usuario no tiene que
# instalar nada): onnxruntime (recorte IA), ffmpeg y ffprobe
# (vídeos/MP4/stickers) y mpv (sonido del editor). El modelo del recorte se
# baja con un clic desde la app.
set -euo pipefail
cd "$(dirname "$0")/../.."
P=mingw-w64-ucrt-x86_64
# MSYS2 no admite actualizaciones a medias: con paquetes viejos, el ffmpeg
# nuevo pedía libz-1.dll y la zlib instalada solo traía zlib1.dll (error
# 0xc0000135 en Windows). Se actualiza todo antes (2 pasadas: núcleo y resto).
pacman -Syuu --noconfirm || true
pacman -Syuu --noconfirm
pacman -S --noconfirm --needed \
    $P-pyinstaller $P-pyinstaller-hooks-contrib $P-python-pip \
    $P-ffmpeg $P-mpv unzip

mkdir -p build/wheels
# onnxruntime: el paquete de MSYS2 viene sin su módulo de Python, así que se
# usa la DLL oficial de Microsoft por su API en C (animalinux/core/ort_capi.py)
ORT=onnxruntime-win-x64-1.31.1
if [ ! -f build/ort/onnxruntime.dll ]; then
    curl -fL -o build/wheels/$ORT.zip https://github.com/microsoft/onnxruntime/releases/download/v1.31.1/$ORT.zip
    echo "5869e26bb25314375f2d5ef1877e3ea06b1543d6c710e6e4a1ec2f7177ab4b2c  build/wheels/$ORT.zip" | sha256sum -c
    rm -rf build/ort && mkdir -p build/ort
    unzip -j -o -q build/wheels/$ORT.zip "$ORT/lib/onnxruntime.dll" "$ORT/lib/onnxruntime_providers_shared.dll" "$ORT/LICENSE" -d build/ort
fi
# onnxruntime.dll necesita el runtime de Visual C++ (MSVCP140, VCRUNTIME140…),
# que un Windows recién instalado NO trae: van al lado de la DLL (copia local
# permitida por Microsoft). Salen del wheel msvc-runtime (DLL firmadas por
# Microsoft), con huella fija.
if [ ! -f build/ort/vcruntime140_1.dll ]; then
    VC=msvc_runtime-14.51.36231-cp314-cp314-win_amd64.whl
    curl -fL -o build/wheels/$VC https://files.pythonhosted.org/packages/57/99/0571bb13baed5596b7b941254a51ed1bb70fa81e6f8d2bac25b104a84aa3/$VC
    echo "55a017355394fa78f87dbab6967cf2131398671ca0a77f8c97dadfc6c6f3de38  build/wheels/$VC" | sha256sum -c
    for d in msvcp140 msvcp140_1 vcruntime140 vcruntime140_1; do
        unzip -j -o -q build/wheels/$VC "msvc_runtime-14.51.36231.data/data/Scripts/$d.dll" -d build/ort
    done
fi
ANIMALINUX_ORT_LIB="$(cygpath -w "$PWD/build/ort/onnxruntime.dll")" python -c "
from animalinux.core import ort_capi; ort_capi.api()
print('onnxruntime (C) OK')"

VERSION=$(python -c "import tomllib;print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])")
python packaging/windows/make_logo.py
rm -rf build/win-dist build/win-work
pyinstaller --noconfirm --clean --distpath build/win-dist --workpath build/win-work \
    packaging/windows/animalinux.spec
# ffmpeg, ffprobe y mpv con sus DLL → AnimaWin/tools (run_animalinux.py los pone en el PATH)
python packaging/windows/collect_tools.py build/win-dist/AnimaWin/tools ffmpeg ffprobe mpv
# prueba real: arrancan solos, sin MSYS2 en el PATH (como en el equipo del usuario)
(cd build/win-dist/AnimaWin/tools && PATH=/c/Windows/System32 ./ffmpeg.exe -version | head -1 \
    && PATH=/c/Windows/System32 ./ffprobe.exe -version | head -1 \
    && PATH=/c/Windows/System32 ./mpv.exe --version | head -1)
echo "Listo: build/win-dist/AnimaWin. Ahora, en PowerShell:"
echo "  packaging\\windows\\build-installer.ps1 -Version $VERSION"
