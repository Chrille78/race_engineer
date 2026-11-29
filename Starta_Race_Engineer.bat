@echo off
title Race Engineer
cd /d "%~dp0"
rem cmd /k: fonstret star kvar efter Ctrl+C sa att loggen gar att lasa
cmd /k python race_engineer.py
