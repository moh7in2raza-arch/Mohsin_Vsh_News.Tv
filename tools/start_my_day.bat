@echo off

echo =====================
echo PROJECT STATUS
echo =====================

git status

echo.
echo =====================
echo LAST COMMITS
echo =====================

git log --oneline -5

echo.
echo =====================
echo TESTS
echo =====================

python -m pytest -q

pause
