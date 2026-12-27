@echo off
rem Doppelklick startet die Gaesteliste und oeffnet die Seite fuer den PC.
py -3 "%~dp0companion.py" --oeffnen %*
pause
