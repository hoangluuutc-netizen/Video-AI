@echo off
chcp 65001 >nul
setlocal
if "%~1"=="" (
  echo Kéo thả video dài vào tệp cat-video-dai.bat để quét và dựng clip.
  pause
  exit /b 2
)
pushd "%~dp0"
set "VIDEO=%~1"
set /p "SAN_PHAM=Mã sản phẩm (Enter để bỏ qua): "
if "%SAN_PHAM%"=="" (
  .venv\Scripts\python -m kvai cat-dai tu-dong "%VIDEO%"
) else (
  .venv\Scripts\python -m kvai cat-dai tu-dong "%VIDEO%" --san-pham "%SAN_PHAM%"
)
pause
popd
endlocal
