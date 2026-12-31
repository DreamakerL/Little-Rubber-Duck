@echo off
chcp 65001 >nul
setlocal

echo ========================================================
echo   Desktop Rubber Duck - One-Click Standalone .exe Builder
echo ========================================================
echo.

cd /d "%~dp0code"

echo [1/3] Checking PyInstaller, PySide6 and pygame-ce...
python -c "import PyInstaller, PySide6, pygame.mixer" >nul 2>&1
if errorlevel 1 (
    echo Installing missing dependencies via pip...
    python -m pip install pyinstaller -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install dependencies. Please check Python / network.
        pause
        exit /b 1
    )
)

echo.
echo [2/3] Packing standalone .exe with duck.ico and bundled assets...
python -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --onefile ^
    --windowed ^
    --name "DesktopRubberDuck" ^
    --version-file "%~dp0tools\windows_version.txt" ^
    --icon "%~dp0code\assets\duck.ico" ^
    --add-data "%~dp0code\assets;assets" ^
    --distpath "%~dp0release" ^
    --workpath "%~dp0build" ^
    --specpath "%~dp0build" ^
    --exclude-module PySide6.QtWebEngineCore ^
    --exclude-module PySide6.QtWebEngineWidgets ^
    --exclude-module PySide6.QtQuick ^
    --exclude-module PySide6.QtQml ^
    --exclude-module PySide6.Qt3DCore ^
    --exclude-module PySide6.QtMultimedia ^
    --exclude-module numpy ^
    --exclude-module pygame.tests ^
    --exclude-module pygame.examples ^
    "%~dp0code\main.py"

if errorlevel 1 (
    echo.
    echo [ERROR] Build failed! Check the error log above.
    pause
    exit /b 1
)

echo.
echo [3/3] Build SUCCESS!
echo Output file: "%~dp0release\DesktopRubberDuck.exe"
echo You can copy this single .exe to any Windows PC and run it directly!
echo.
pause
