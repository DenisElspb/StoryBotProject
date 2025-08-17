@echo off
echo === Отключение pager в Git ===
echo.

echo Текущий pager:
git config --global core.pager
echo.

echo Отключаем pager...
git config --global core.pager ""
echo.

echo Проверяем результат:
git config --global core.pager
echo.

echo === Готово ===
pause
