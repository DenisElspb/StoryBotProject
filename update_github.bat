@echo off
chcp 65001 >nul
echo ===============================================
echo      Update GitHub - simple flow (like before)
echo ===============================================

echo 1) Staging all changes...
git add -A
if %ERRORLEVEL% NEQ 0 (
  echo ERROR: git add failed.
  pause
  exit /b 1
)

echo 2) Committing...
git commit -m "chore: update after Stage 1 (same flow as before)"
if %ERRORLEVEL% NEQ 0 (
  echo Note: nothing to commit or commit failed. Continuing.
)

echo 3) Pushing...
git push
if %ERRORLEVEL% NEQ 0 (
  echo Push failed, trying pull --rebase, then push...
  git pull --rebase
  if %ERRORLEVEL% NEQ 0 (
    echo ERROR: pull --rebase failed. Resolve conflicts and retry.
    pause
    exit /b 1
  )
  git push
  if %ERRORLEVEL% NEQ 0 (
    echo ERROR: push failed after rebase. Check credentials/network.
    pause
    exit /b 1
  )
)

echo ===============================================
echo   SUCCESS (or already up-to-date)
echo ===============================================
pause
