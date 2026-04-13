@echo off
title Traffic Generator - Clean Version
echo Starting Traffic Generator...
echo.
echo [INFO] All console errors have been suppressed for clean operation
echo [INFO] Application will run in background with minimal output
echo [INFO] Press Ctrl+C to stop if needed
echo.

python traffic_generator.py

if errorlevel 1 (
    echo.
    echo [ERROR] Application encountered an error
    pause
) else (
    echo.
    echo [INFO] Application closed successfully
)
