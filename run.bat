@echo off
setlocal

set PY=python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe
set EDITION=%1
if "%EDITION%"=="" set EDITION=ultimate

REM Install tools and project deps (quiet)
%PY% -m pip install -q --upgrade pip >NUL 2>&1
%PY% -m pip install -q black ruff >NUL 2>&1
if exist requirements.txt %PY% -m pip install -q -r requirements.txt >NUL 2>&1

REM Format and lint-fix
%PY% -m black .
%PY% -m ruff check --fix .

REM Choose script by edition
set SCRIPT=
if /I "%EDITION%"=="basic" set SCRIPT=fortnite_skin_detector.py
if /I "%EDITION%"=="advanced" set SCRIPT=fortnite_detector_advanced.py
if /I "%EDITION%"=="ultimate" set SCRIPT=fortnite_detector_ultimate.py

REM Optional model arg as %2
set MODEL=%2
if "%MODEL%"=="" (
  %PY% "%SCRIPT%"
) else (
  %PY% "%SCRIPT%" --model "%MODEL%"
)
