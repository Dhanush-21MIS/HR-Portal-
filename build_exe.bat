@echo off
cd /d "%~dp0"
set "DBDIR=%APPDATA%\HR_Tracker"
set "DB=%APPDATA%\HR_Tracker\hr.db"

echo Closing any running HR_Tracker...
taskkill /f /im HR_Tracker.exe >nul 2>&1
timeout /t 2 /nobreak >nul

if not exist db_backup mkdir db_backup
if not exist "%DBDIR%" mkdir "%DBDIR%"
for /f %%i in ('powershell -nologo -command "Get-Date -Format yyyyMMdd_HHmmss"') do set "STAMP=%%i"

rem --- Keep a copy of any database left in dist ---
if exist dist\hr.db copy /y dist\hr.db "db_backup\dist_%STAMP%.db" >nul || goto fail

rem --- Restore only if the main database is missing ---
if exist "%DB%" goto backup
if exist dist\hr.db (
  copy /y dist\hr.db "%DB%" >nul || goto fail
  goto backup
)
if exist db_backup\hr_latest.db copy /y db_backup\hr_latest.db "%DB%" >nul || goto fail

:backup
if not exist "%DB%" goto build
copy /y "%DB%" "db_backup\hr_%STAMP%.db" >nul || goto fail
copy /y "%DB%" db_backup\hr_latest.db >nul || goto fail
echo Database backed up to db_backup\

:build
echo Cleaning old build...
rmdir /s /q build >nul 2>&1
rmdir /s /q dist >nul 2>&1
if exist dist\HR_Tracker.exe goto fail

py -m pip install flask openpyxl pyinstaller pillow || goto fail

py -c "import base64,hr_tracker as h; assert all(base64.b64decode(s).rstrip().endswith(b'\xff\xd9') for s in (h.MEGA_LOGO_JPEG_B64,h.OXY_LOGO_JPEG_B64)), 'LOGO MISSING OR CUT OFF'" || goto fail

py -m PyInstaller --clean --noconfirm --onefile --noconsole --name HR_Tracker hr_tracker.py || goto fail
if not exist dist\HR_Tracker.exe goto fail

echo.
echo Built: dist\HR_Tracker.exe
echo Your data is in %DB%
pause
exit /b 0

:fail
echo.
echo BUILD FAILED - see the error above. Backups are in db_backup\
pause
exit /b 1
