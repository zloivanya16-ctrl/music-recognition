from importlib.metadata import distributions
from pathlib import Path
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

root = Path(SPECPATH)
model = root / "vosk-model-small-ru-0.22"
if not (model / "am" / "final.mdl").is_file():
    raise SystemExit("Vosk model missing. Download and extract the model listed in README.md.")

datas = [
    (str(root / "assets"), "assets"),
    (str(model), model.name),
    (str(root / "THIRD_PARTY_NOTICES.md"), "licenses"),
    (str(root / "licenses" / "Apache-2.0.txt"), "licenses"),
]
datas += collect_data_files("customtkinter")
for package in distributions():
    for item in package.files or ():
        if ".dist-info" in str(item) and any(
            name in item.name.casefold() for name in ("license", "copying", "notice")
        ):
            source = item.locate()
            if source.is_file():
                datas.append((str(source), f"licenses/{item.parts[0]}"))

python_license = Path(sys.base_prefix) / "LICENSE.txt"
if python_license.is_file():
    datas.append((str(python_license), "licenses/python"))

binaries = collect_dynamic_libs("vosk")
binaries += collect_dynamic_libs("uiautomation", search_patterns=["*X64.dll"])
binaries += collect_dynamic_libs("_sounddevice_data", search_patterns=["libportaudio64bit.dll",
                                                                    "libportaudio64bit-asio.dll"])
a = Analysis(
    [str(root / "desktop.py")],
    pathex=[str(root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=["pkg_resources", "winrt.windows.foundation.collections", "winrt.windows.storage.streams"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="MusicRecognition", icon=str(root / "assets" / "waveform.ico"),
    console=False, upx=False,
)
