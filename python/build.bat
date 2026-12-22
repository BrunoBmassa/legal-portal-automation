@echo off
REM Gera os dois executaveis chamados pelo fluxo (coloque-os em %PastaBase%\Automação\)
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --onefile --windowed --clean --noconfirm --collect-all openpyxl --name gerar_csv gerar_csv.py
python -m PyInstaller --onefile --windowed --clean --noconfirm --name classificar classificar.py
echo.
echo Executaveis em dist\gerar_csv.exe e dist\classificar.exe
