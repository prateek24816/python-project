PYTHON CHESS
============
Requires Python 3.14 (the libraries are downloaded for the Python version that runs the installer).

Folder layout
  game/        ai.py (START HERE: the computer player and the search),
               heuristics.py (the evaluation functions - add or remove heuristics here),
               chess_game.py (board, drawing, menus, mouse - a module used by ai.py),
               helper.py (finds folders, sets up libraries)
  images/      the 12 piece PNGs: wK wQ wR wB wN wP bK bQ bR bB bN bP
  installers/  installer.py + requirements.txt
  libs/        win/ linux/ mac/  (filled automatically)

How to run
in a terminal:  python game/ai.py

First run: if libs/ is empty for this system, the game runs the installer and
downloads what it needs (internet needed once).

To prepare a fully offline folder for ALL systems before sharing:
  python installers/installer.py

Start menu: 1 = Player vs Computer (you are White), 2 = Computer vs Computer (choose a heuristic for each side).
Controls: click a piece, then a square. ESC = back to the menu. F or F11 = fullscreen. SPACE = play again after game over.
If a launcher does nothing, run the terminal command above to see the error.
