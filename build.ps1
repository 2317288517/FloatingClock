$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --onefile --name FloatingClock --paths src --icon assets\clock.ico --version-file version.txt --distpath delivery src\main.py
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
Copy-Item -Path docs\* -Destination delivery -Recurse -Force
