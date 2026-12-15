@echo off
chcp 65001 >nul
setlocal
if "%~1"=="" (
  echo Keo tha video dai vao tep cat-video-dai.bat de quet va dung clip.
  pause
  exit /b 2
)
pushd "%~dp0"
set "VIDEO=%~1"
set /p "SAN_PHAM=Ma san pham (Enter de bo qua): "
if "%SAN_PHAM%"=="" (
  .venv\Scripts\python -m kvai cat-dai tu-dong "%VIDEO%"
) else (
  .venv\Scripts\python -m kvai cat-dai tu-dong "%VIDEO%" --san-pham "%SAN_PHAM%"
)
pause
popd
endlocal
