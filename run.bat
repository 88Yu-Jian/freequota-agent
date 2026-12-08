@echo off
setlocal
cd /d "%~dp0"
title freequota-agent
echo.
echo  ================================================
echo   freequota-agent   只用各平台免费额度的个人 Agent
echo  ================================================
echo.
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY (
  echo   没有找到 Python 3.9 或更高版本。
  echo   请先到 https://www.python.org/downloads/ 安装，
  echo   安装时务必勾选 "Add Python to PATH"。
  echo.
  pause
  exit /b 1
)
if "%~1"=="" goto interactive
%PY% fqa.py %*
goto end
:interactive
echo   直接输入问题就能聊，输入 exit 退出。
echo   天气 / 翻译 / 搜索 / 画图 / 计算 这类请求不消耗模型额度。
echo.
%PY% fqa.py chat
:end
endlocal
