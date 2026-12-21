@echo off
title Smart Parking System - Full Stack Launcher
color 0A
cls

echo.
echo  ==========================================
echo    SMART PARKING SYSTEM - FULL STACK
echo    Launcher v2.0
echo  ==========================================
echo.

:: Get local IP address
for /f "tokens=4 delims= " %%I in ('route print 0.0.0.0 ^| findstr /C:"0.0.0.0" ^| head -1') do set LOCAL_IP=%%I
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /i "IPv4"') do (
    set LOCAL_IP=%%a
    goto :got_ip
)
:got_ip
set LOCAL_IP=%LOCAL_IP: =%

echo  Detected Local IP: %LOCAL_IP%
echo.

:: === Step 1: Check Python ===
echo [1/3] Checking Python...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo  [ERROR] Python not found! Please install Python 3.8+
    pause
    exit /b 1
)
echo  Python OK

:: === Step 2: Check/Install Python dependencies ===
echo [2/3] Checking Python dependencies...
pip show flask >nul 2>&1
if %errorlevel% neq 0 (
    echo  Installing Python packages...
    pip install -r requirements.txt
)
pip show flask-jwt-extended >nul 2>&1
if %errorlevel% neq 0 (
    pip install flask-jwt-extended flask-cors flask-limiter
)
echo  Python dependencies OK

:: === Step 3: Check Node.js ===
echo [3/3] Checking Node.js...
node --version >nul 2>&1
if %errorlevel% neq 0 (
    echo  [WARNING] Node.js not found. Web App will not start.
    echo  Install Node.js from https://nodejs.org
    set NO_NODE=1
) else (
    echo  Node.js OK
    set NO_NODE=0
)

echo.
echo  ==========================================
echo    STARTING ALL SERVICES...
echo  ==========================================
echo.

:: === Start Python Backend (GUI + API) ===
echo  [STARTING] Python Backend (GUI + API Server on :5003)...
start "Smart Parking - Backend" cmd /k "cd /d %~dp0 && python main.py"
timeout /t 3 /nobreak >nul

:: === Start React Web App ===
if "%NO_NODE%"=="0" (
    echo  [STARTING] React Web App on :5173...
    cd /d %~dp0\web_app
    if not exist node_modules (
        echo  First time: Installing npm packages...
        call npm install
    )
    start "Smart Parking - Web App" cmd /k "npm run dev"
    cd /d %~dp0
    timeout /t 2 /nobreak >nul
)

echo.
echo  ==========================================
echo    ALL SYSTEMS STARTED!
echo  ==========================================
echo.
echo   Desktop GUI         : Running in separate window
echo   Web Dashboard       : http://localhost:5002
echo   REST API            : http://localhost:5003
echo   API Docs            : http://localhost:5003/docs
echo   Customer Web App    : http://localhost:5173
echo.
echo   -- MOBILE ACCESS (Same WiFi Network) --
echo   API for Mobile App  : http://%LOCAL_IP%:5003
echo   Customer Web App    : http://%LOCAL_IP%:5173
echo.
echo   Scan QR or type the above address in your mobile browser.
echo  ==========================================
echo.
pause
