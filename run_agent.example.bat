@echo off
setlocal

rem Copy this file to run_agent.bat and update PROJECT_DIR.
set PROJECT_DIR=E:\ua\aiagent

cd /d "%PROJECT_DIR%"

if not exist logs mkdir logs

call :load_user_env SERPAPI_API_KEY
call :load_user_env TAVILY_API_KEY
call :load_user_env SMTP_HOST
call :load_user_env SMTP_PORT
call :load_user_env SMTP_USERNAME
call :load_user_env SMTP_PASSWORD
call :load_user_env SMTP_FROM

for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HH-mm-ss"') do set RUN_TIMESTAMP=%%i
set LOG_FILE=logs\agent-%RUN_TIMESTAMP%.log

echo Job Finder Agent run started at %DATE% %TIME% > "%LOG_FILE%"
echo Working directory: %CD% >> "%LOG_FILE%"
echo. >> "%LOG_FILE%"

python main.py >> "%LOG_FILE%" 2>&1
set EXIT_CODE=%ERRORLEVEL%

echo. >> "%LOG_FILE%"
echo Job Finder Agent finished at %DATE% %TIME% with exit code %EXIT_CODE%. >> "%LOG_FILE%"

exit /b %EXIT_CODE%

:load_user_env
for /f "usebackq delims=" %%v in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('%~1', 'User')"`) do set "%~1=%%v"
exit /b 0
