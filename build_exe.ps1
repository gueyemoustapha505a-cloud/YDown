# Build standalone Windows executable for YDown using Nuitka
$ErrorActionPreference = "Stop"

python -m nuitka `
    --mode=onefile `
    --mingw64 `
    --low-memory `
    --assume-yes-for-downloads `
    --enable-plugin=pyside6 `
    --windows-console-mode=disable `
    --windows-icon-from-ico=assets/ydown.ico `
    --product-name=YDown `
    --file-description="YDown - YouTube Video & Audio Downloader" `
    --file-version=1.0.0 `
    --product-version=1.0.0 `
    --output-dir=dist `
    --output-filename=YDown.exe `
    --remove-output `
    main.py
