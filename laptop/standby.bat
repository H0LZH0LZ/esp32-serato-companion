@echo off
rem Doppelklick startet das Standby-Licht sofort, wenn kein Song laeuft.
py -3 "%~dp0companion.py" --standby
timeout /t 3 >nul
