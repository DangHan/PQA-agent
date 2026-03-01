@echo off
REM Test script for mock mode interactive flow (Windows)

setlocal enabledelayedexpansion

set HOST=http://localhost:8000
set PYTHON_PATH=%CD%

echo.
echo ========================================
echo 🧪 MOCK MODE TESTING (Windows)
echo ========================================
echo.

REM Check if server is running
echo 🔍 Checking if server is running...
curl -s %HOST%/docs >nul 2>&1
if errorlevel 1 (
    echo ✗ Server not running on %HOST%
    echo   Please run: python src/agent/api/server.py
    echo   Or: uvicorn src.agent.api.server:app --port 8000
    pause
    exit /b 1
)
echo ✓ Server is running
echo.

REM Test 1: Only Project Name (Incomplete)
echo ========================================
echo TEST 1: Only Project Name (Incomplete)
echo ========================================
echo Input: Dự án: PROJ1
echo.
echo Response:
curl -X POST %HOST%/check-release ^
    -H "Content-Type: application/json" ^
    -d "{\"input_text\": \"Dự án: PROJ1\"}"
echo.
echo.

REM Test 2: Project + Time Range (Still Incomplete)
echo ========================================
echo TEST 2: Project + Time Range (Still Incomplete)
echo ========================================
echo Input: Dự án: PROJ2 + Time range
echo.
echo Response:
curl -X POST %HOST%/check-release ^
    -H "Content-Type: application/json" ^
    -d "{\"input_text\": \"Dự án: PROJ2\nThời gian: 01/01/2026 - 30/06/2026\"}"
echo.
echo.

REM Test 3: Complete Input with 1 Release
echo ========================================
echo TEST 3: Complete Input with 1 Release
echo ========================================
echo Response:
curl -X POST %HOST%/check-release ^
    -H "Content-Type: application/json" ^
    -d "{\"input_text\": \"Dự án: PROJ3\nThời gian: 01/01/2026 - 30/06/2026\nRelease 1 - Ngày: 02/03/2026\nSản phẩm bàn giao: Detail Design, Source code\"}"
echo.
echo.

REM Test 4: Multiple Releases
echo ========================================
echo TEST 4: Multiple Releases
echo ========================================
echo Response:
curl -X POST %HOST%/check-release ^
    -H "Content-Type: application/json" ^
    -d "{\"input_text\": \"Dự án: PROJ4\nThời gian: 01/01/2026 - 31/12/2026\nRelease 1 - 02/03 - DD, Source\nRelease 2 - 30/06 - IT Report, ST Report\"}"
echo.
echo.

echo ========================================
echo ✓ Tests complete!
echo ========================================
echo.
echo Summary:
echo   Test 1 & 2: Should show REQUEST_MORE_INFO (asking for more)
echo   Test 3 & 4: Should show PQA Report (with mock files)
echo.
echo Next steps:
echo   1. Check responses above
echo   2. Run: python test_mock_flow.py (for detailed diagnostics)
echo   3. Check .env for USE_MOCK_GRAPH=true
echo.
pause
