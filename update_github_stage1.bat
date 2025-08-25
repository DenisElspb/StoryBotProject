@echo off
chcp 65001 >nul
echo ===============================================
echo   StoryBotProject - Update GitHub (Stage 1)
echo ===============================================
echo.
echo 1) Checking git status...
git status
echo.

echo 2) Staging all changes...
git add -A
if %ERRORLEVEL% NEQ 0 (
  echo ERROR: git add failed.
  pause
  exit /b 1
)

echo 3) Committing changes...
git commit -m "Stage 1 complete: env, linters, pre-commit, logging; docs synced"
if %ERRORLEVEL% NEQ 0 (
  echo Note: Nothing to commit or commit failed. Continuing.
)

echo 4) Checking remote 'origin'...
git remote get-url origin >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
  echo WARNING: No remote 'origin' is set. Skipping push.
  echo To set it: git remote add origin https://github.com/<USER>/StoryBotProject.git
  echo Then push: git push -u origin main
  pause
  exit /b 0
)

echo 5) Pushing to GitHub...
git push
if %ERRORLEVEL% NEQ 0 (
  echo Push failed, trying to pull with rebase then push...
  git pull --rebase
  if %ERRORLEVEL% NEQ 0 (
    echo ERROR: git pull --rebase failed. Resolve conflicts and retry.
    pause
    exit /b 1
  )
  git push
  if %ERRORLEVEL% NEQ 0 (
    echo ERROR: git push failed after rebase. Please check auth or network.
    pause
    exit /b 1
  )
)

echo.
echo ===============================================
echo   SUCCESS: GitHub repository updated
echo ===============================================

pause
