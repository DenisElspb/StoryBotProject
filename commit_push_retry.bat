@echo off
chcp 65001 >nul
echo ===============================================
echo   Commit & Push with pre-commit retry (Stage 1)
echo ===============================================
setlocal EnableDelayedExpansion

set MAX_TRIES=3
set TRY=1

:try_commit
echo.
echo [!] Attempt !TRY! / %MAX_TRIES%
git add -A
git commit -m "chore: stage1 finalize (try !TRY!)"
if %ERRORLEVEL% NEQ 0 (
  echo Commit failed (likely pre-commit modified files). Re-adding changes...
  if !TRY! GEQ %MAX_TRIES% (
    echo ❌ Reached max retries. Resolve issues and try again.
    goto end
  )
  set /a TRY+=1
  goto try_commit
)

echo.
echo Pushing to origin...
git push
if %ERRORLEVEL% NEQ 0 (
  echo Push failed, trying pull --rebase then push...
  git pull --rebase
  if %ERRORLEVEL% NEQ 0 (
    echo ❌ pull --rebase failed. Resolve conflicts and retry.
    goto end
  )
  git push
  if %ERRORLEVEL% NEQ 0 (
    echo ❌ push still failing. Check auth/network.
    goto end
  )
)

echo.
echo ✅ Success: changes pushed to GitHub.

:end
pause
