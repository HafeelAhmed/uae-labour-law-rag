@echo off
rem Double-click this file to start the full local version.
title UAE labour law questions
cd /d "%~dp0"

if not exist pyproject.toml (
  echo The other project files are missing. If this came as a ZIP file,
  echo right-click the ZIP, choose "Extract All", and start this file from the new folder.
  goto failed
)
where uv >nul 2>nul
if errorlevel 1 (
  echo The program "uv" is missing. It installs Python and the packages.
  echo   1. Open PowerShell and run:  winget install --id=astral-sh.uv -e
  echo   2. Close all windows like this one and start this file again.
  goto failed
)
echo Checking the installation. The first time takes a few minutes ...
uv sync --locked --no-dev --inexact --quiet
if errorlevel 1 (
  echo.
  echo The installation failed. The reason is above. Usual causes:
  echo   - No internet connection.
  echo   - Visual Studio 2022 or its Build Tools are missing. Get the free "Build Tools
  echo     for Visual Studio 2022" and choose "Desktop development with C++".
  goto failed
)
uv run --no-sync python -m uae_rag.start
if errorlevel 1 goto failed
goto end

:failed
echo.
echo Not started.

:end
echo.
pause
