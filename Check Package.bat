@echo off
chcp 65001 >nul
cd /d "%~dp0app"
"%~dp0runtime\python\python.exe" -c "import sys; sys.path.insert(0, 'src'); from royale import card_intel, deck_library; print('cards', card_intel.meta()); d, n = deck_library.all_decks(); print('decks', len(d), n)"
pause
