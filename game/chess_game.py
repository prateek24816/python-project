"""
chess_game.py  -  the chess GAME as a module (board, drawing, menus, mouse input).

This file does not start by itself. It is imported by ai.py, which supplies the
computer's brain and the list of heuristics, and calls run_game():

    import chess_game
    chess_game.run_game(make_computer, heuristic_info, default_name)

Two modes (chosen in the start menu):
  * Player vs Computer    the human is WHITE (clicks the pieces), the computer is BLACK
  * Computer vs Computer  a heuristic is chosen for White and one for Black
"""

import os
import sys

# >>> CHANGE 1 (no more freezing): threading lets the AI think in the background <<<
import threading
# <<< END CHANGE 1 <<<

import helper

# Make sure the libraries are available BEFORE importing them
helper.first_run_setup()

import chess
import pygame

# =====================================================================
# CONFIGURATION
# =====================================================================

# Who plays which side in "Player vs Computer" (fixed)
PLAYER_COLOR = chess.WHITE
COMPUTER_COLOR = chess.BLACK

# >>> NEW (modes): settings for the two game modes <<<
MOVE_DELAY_MS = 600     # Computer vs Computer: pause after each move so you can follow the game
# <<< END NEW <<<

# Folder with the piece images (set up in helper.py)
IMAGE_DIR = helper.IMAGE_DIR

# Window / board size
WIDTH, HEIGHT = 1024, 1024
SQ_SIZE = WIDTH // 8

# Colors (R, G, B)
LIGHT_SQUARE = (238, 238, 210)
DARK_SQUARE = (118, 150, 86)
HIGHLIGHT = (186, 202, 68)      # selected piece
LAST_MOVE = (246, 232, 120)     # squares of the computer's last move
HINT_NORMAL = (100, 100, 100)   # legal-move dots
HINT_CHECK = (220, 50, 50)      # legal-move dots while in check
CHECK_SQUARE = (220, 50, 50)    # king square when in check
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GOLD = (255, 215, 0)

# >>> NEW (modes): colors of the menu buttons <<<
BUTTON = (47, 70, 32)
BUTTON_TEXT = (238, 238, 210)
# <<< END NEW <<<

# These are created in init_display() (importing this module opens no window)
screen = None
title_font = None
msg_font = None
status_font = None
small_font = None    # NEW (modes): used for the heuristic descriptions

# Piece images are stored here, e.g. IMAGES["wK"]
IMAGES = {}


# =====================================================================
# SETUP HELPERS
# =====================================================================

def init_display():
    """Start pygame, open the window and create the fonts."""
    global screen, title_font, msg_font, status_font, small_font

    pygame.init()

    # SCALED lets the 1024x1024 game stretch to any screen size in fullscreen,
    # and pygame automatically converts mouse clicks to the right board square.
    screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED | pygame.RESIZABLE)
    pygame.display.set_caption("CHESS")

    title_font = pygame.font.SysFont("arial", 100, bold=True)
    msg_font = pygame.font.SysFont("arial", 50, bold=True)
    status_font = pygame.font.SysFont("arial", 36, bold=True)
    small_font = pygame.font.SysFont("arial", 28)       # NEW (modes)


def load_images():
    """Load all 12 piece images and scale them to fit one square."""
    piece_names = ["wK", "wQ", "wR", "wB", "wN", "wP",
                   "bK", "bQ", "bR", "bB", "bN", "bP"]

    for name in piece_names:
        path = os.path.join(IMAGE_DIR, f"{name}.png")
        try:
            image = pygame.image.load(path)
        except FileNotFoundError:
            print(f"Error: Could not find '{path}'. Make sure the folder and files exist!")
            pygame.quit()
            sys.exit()
        IMAGES[name] = pygame.transform.scale(image, (SQ_SIZE, SQ_SIZE))


# =====================================================================
# COORDINATE HELPERS
# =====================================================================
# python-chess numbers squares 0-63 with rank 0 at the BOTTOM (white side).
# The screen has row 0 at the TOP, so the row must be flipped (7 - rank).

def square_to_rect(square):
    """Chess square (0-63) -> pixel rectangle on the screen."""
    col = chess.square_file(square)
    row = 7 - chess.square_rank(square)
    return pygame.Rect(col * SQ_SIZE, row * SQ_SIZE, SQ_SIZE, SQ_SIZE)


def pixel_to_square(x, y):
    """Mouse position in pixels -> chess square (0-63)."""
    col = x // SQ_SIZE
    row = 7 - (y // SQ_SIZE)
    return chess.square(col, row)


# =====================================================================
# DRAWING FUNCTIONS
# =====================================================================

def draw_board():
    """Draw the 8x8 checkerboard."""
    for row in range(8):
        for col in range(8):
            is_light = (row + col) % 2 == 0
            color = LIGHT_SQUARE if is_light else DARK_SQUARE
            pygame.draw.rect(screen, color,
                             (col * SQ_SIZE, row * SQ_SIZE, SQ_SIZE, SQ_SIZE))


def draw_pieces(board):
    """Draw every piece currently on the board."""
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is None:
            continue

        color_letter = "w" if piece.color == chess.WHITE else "b"
        piece_name = color_letter + piece.symbol().upper()   # e.g. "wK"
        screen.blit(IMAGES[piece_name], square_to_rect(square))


def draw_last_move_highlight(board):
    """Paint the two squares of the last move (so you can see what the computer did)."""
    if board.move_stack:
        last = board.peek()
        pygame.draw.rect(screen, LAST_MOVE, square_to_rect(last.from_square))
        pygame.draw.rect(screen, LAST_MOVE, square_to_rect(last.to_square))


def draw_check_highlight(board):
    """Paint the king's square red when the current player is in check."""
    if board.is_check():
        king_square = board.king(board.turn)
        if king_square is not None:
            pygame.draw.rect(screen, CHECK_SQUARE, square_to_rect(king_square))


def draw_selection_highlight(selected_square):
    """Paint the selected square."""
    if selected_square is not None:
        pygame.draw.rect(screen, HIGHLIGHT, square_to_rect(selected_square))


def draw_move_hints(board, selected_square):
    """Draw a dot on empty squares and a ring on capturable squares."""
    if selected_square is None:
        return

    hint_color = HINT_CHECK if board.is_check() else HINT_NORMAL

    for move in board.legal_moves:
        if move.from_square != selected_square:
            continue

        center = square_to_rect(move.to_square).center

        if board.piece_at(move.to_square):
            # Capture: hollow ring
            pygame.draw.circle(screen, hint_color, center, SQ_SIZE // 2 - 10, 8)
        else:
            # Normal move: filled dot
            pygame.draw.circle(screen, hint_color, center, SQ_SIZE // 6)


def draw_text_at(text, font, color, center):
    """Draw text around the point 'center' with a small black shadow."""
    text_surface = font.render(text, True, color)
    shadow_surface = font.render(text, True, BLACK)
    rect = text_surface.get_rect(center=center)

    screen.blit(shadow_surface, rect.move(3, 3))
    screen.blit(text_surface, rect)


def draw_text_centered(text, font, color, y_offset=0):
    """Draw text in the middle of the screen (y_offset moves it up or down)."""
    draw_text_at(text, font, color, (WIDTH // 2, HEIGHT // 2 + y_offset))


def draw_status(text):
    """Small message at the bottom of the board, e.g. 'Computer is thinking...'."""
    draw_text_centered(text, status_font, WHITE, HEIGHT // 2 - 40)


# =====================================================================
# MENUS  (NEW: start menu and the Computer-vs-Computer setup screen)
# =====================================================================
# >>> NEW (modes) <<<
# The layout functions only return rectangles. The same rectangles are used to
# DRAW the buttons and to find out which button the mouse clicked.

def menu_layout():
    """Rectangles of the two buttons on the start menu."""
    return {
        "pvc": pygame.Rect(WIDTH // 2 - 350, 500 - 60, 700, 120),
        "cvc": pygame.Rect(WIDTH // 2 - 350, 660 - 60, 700, 120),
    }


def setup_layout(count):
    """
    Rectangles for the heuristic setup screen: a column of 'count' buttons for
    White (left) and for Black (right), plus the Start and Back buttons.
    The rows get smaller when there are many heuristics so they still fit.
    """
    row_height = min(76, 520 // count)
    layout = {"white": [], "black": []}
    for i in range(count):
        y = 270 + i * row_height
        layout["white"].append(pygame.Rect(52, y, 440, row_height - 8))
        layout["black"].append(pygame.Rect(532, y, 440, row_height - 8))
    layout["start"] = pygame.Rect(WIDTH // 2 - 180, 885, 360, 90)
    layout["back"] = pygame.Rect(40, 960, 160, 56)
    return layout


def index_at(rects, position):
    """Index of the rectangle that contains the mouse position (or None)."""
    for i, rect in enumerate(rects):
        if rect.collidepoint(position):
            return i
    return None


def wrap_text(text, font, max_width):
    """Split text into lines that are not wider than max_width pixels."""
    lines, line = [], ""
    for word in text.split():
        trial = word if not line else line + " " + word
        if font.size(trial)[0] <= max_width:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def draw_button(rect, text, font, selected=False):
    """One button: gold when selected, dark green otherwise."""
    fill = GOLD if selected else BUTTON
    text_color = BLACK if selected else BUTTON_TEXT
    pygame.draw.rect(screen, fill, rect, border_radius=14)

    surface = font.render(text, True, text_color)
    screen.blit(surface, surface.get_rect(center=rect.center))


def draw_menu():
    """Start menu: choose the game mode."""
    layout = menu_layout()
    screen.fill(DARK_SQUARE)

    draw_text_centered("CHESS", title_font, LIGHT_SQUARE, -290)
    draw_text_centered("Choose a game mode", status_font, WHITE, -200)

    draw_button(layout["pvc"], "1   Player vs Computer", msg_font)
    draw_button(layout["cvc"], "2   Computer vs Computer", msg_font)

    draw_text_centered("Click an option or press 1 / 2", status_font, WHITE, 300)
    draw_text_centered("F = fullscreen     ESC = back to this menu", small_font, LIGHT_SQUARE, 350)


def draw_setup(heuristic_info, white_choice, black_choice):
    """Computer-vs-Computer setup: pick a heuristic for White and for Black."""
    layout = setup_layout(len(heuristic_info))
    screen.fill(DARK_SQUARE)

    draw_text_at("Computer vs Computer", msg_font, LIGHT_SQUARE, (WIDTH // 2, 80))
    draw_text_at("Choose a heuristic for each side", status_font, WHITE, (WIDTH // 2, 150))
    draw_text_at("WHITE", status_font, GOLD, (272, 230))
    draw_text_at("BLACK", status_font, GOLD, (752, 230))

    for side, choice, column_x in (("white", white_choice, 52), ("black", black_choice, 532)):
        for i, (name, _description) in enumerate(heuristic_info):
            draw_button(layout[side][i], name, status_font, selected=(i == choice))

        # description of the selected heuristic, under its column
        description = heuristic_info[choice][1]
        for line_number, line in enumerate(wrap_text(description, small_font, 440)):
            draw_text_at(line, small_font, LIGHT_SQUARE, (column_x + 220, 770 + 32 * line_number))

    draw_button(layout["start"], "Start Game", msg_font)
    draw_button(layout["back"], "Back", status_font)
# <<< END NEW <<<


# =====================================================================
# GAME LOGIC
# =====================================================================

# >>> NEW (modes): game-over test and message now depend on the mode <<<
def is_finished(board, mode):
    """
    True when the game is over. In Computer vs Computer a draw by repeating the
    same position 3 times is also counted, so two computers can not shuffle forever.
    """
    return board.is_game_over(claim_draw=(mode == "CVC"))


def get_game_over_message(board, mode, side_names):
    """
    Text for the Game Over screen: (title, [extra lines]).
    side_names maps chess.WHITE / chess.BLACK to the heuristic's name.
    """
    result = board.result(claim_draw=(mode == "CVC"))

    if mode == "PVC":
        if result == "1-0":
            return "You Win!", []
        if result == "0-1":
            return "Computer Wins!", []
        return "It's a Draw!", []

    details = [f"White: {side_names[chess.WHITE]}", f"Black: {side_names[chess.BLACK]}"]
    if result == "1-0":
        return "White Wins!", details
    if result == "0-1":
        return "Black Wins!", details
    return "It's a Draw!", details
# <<< END NEW <<<


def build_move(board, from_square, to_square):
    """Create a move; pawns reaching the last rank auto-promote to a queen."""
    piece = board.piece_at(from_square)

    if piece and piece.piece_type == chess.PAWN:
        last_rank = chess.square_rank(to_square) in (0, 7)
        if last_rank:
            return chess.Move(from_square, to_square, promotion=chess.QUEEN)

    return chess.Move(from_square, to_square)


def handle_board_click(board, selected_square, clicked_square):
    """
    Process one click on the board (only called on the player's turn).
    Returns the new selected_square (or None if nothing is selected).
    """
    clicked_piece = board.piece_at(clicked_square)
    clicked_own_piece = clicked_piece is not None and clicked_piece.color == board.turn

    # Nothing selected yet -> select the piece if it belongs to the player
    if selected_square is None:
        return clicked_square if clicked_own_piece else None

    # A piece is already selected -> try to move it
    move = build_move(board, selected_square, clicked_square)
    if move in board.legal_moves:
        board.push(move)
        return None

    # Move was illegal -> switch selection if clicking another own piece
    return clicked_square if clicked_own_piece else None


# >>> CHANGE 2 (no more freezing): the AI now thinks in a background thread <<<
# OLD: play_computer_move() asked the AI for a move and WAITED for the answer,
#      so the window could not be redrawn or moved while the AI was thinking.
# NEW: start_thinking() launches the search in a separate thread and returns
#      straight away. The main loop keeps running and picks up the answer later
#      with push_computer_move().

def _think(board_copy, choose_computer_move, result):
    """Runs inside the background thread: find a move and store it in 'result'."""
    try:
        result["move"] = choose_computer_move(board_copy)
    except Exception as error:          # a crash in the AI must not kill the game
        print("AI error:", error)
        result["move"] = None


def start_thinking(board, choose_computer_move):
    """
    Start the AI in a background thread.
    Returns (thread, result). When thread.is_alive() is False the answer is in
    result["move"]. The AI works on a COPY, so the board on screen is untouched.
    """
    result = {"move": None}
    thread = threading.Thread(target=_think,
                              args=(board.copy(), choose_computer_move, result),
                              daemon=True)    # daemon: closing the window also stops the thread
    thread.start()
    return thread, result


def push_computer_move(board, move):
    """Play the AI's answer on the real board (computer = Black)."""
    # Safety net: never let a bad (or missing) answer from the AI break the game
    if move is None or move not in board.legal_moves:
        move = next(iter(board.legal_moves))

    board.push(move)
# <<< END CHANGE 2 <<<


def toggle_fullscreen():
    """Switch between windowed and fullscreen."""
    pygame.display.toggle_fullscreen()


# =====================================================================
# MAIN LOOP
# =====================================================================

def run_game(make_computer, heuristic_info, default_name):
    """
    Run the game.

    make_computer(name)   returns a function  board -> legal move  that plays
                          with the heuristic called 'name'
    heuristic_info        list of (name, description) for the setup screen
    default_name          heuristic used by the computer in Player vs Computer
    """
    init_display()
    load_images()

    names_list = [name for name, _description in heuristic_info]
    default_index = names_list.index(default_name) if default_name in names_list else 0

    board = chess.Board()
    selected_square = None
    # >>> NEW (modes): the game now starts in a MENU and has more states <<<
    game_state = "MENU"           # MENU -> (SETUP) -> PLAYING -> GAMEOVER -> PLAYING / MENU
    mode = "PVC"                  # "PVC" = Player vs Computer, "CVC" = Computer vs Computer
    white_choice = default_index  # chosen heuristic (index) for White in Computer vs Computer
    black_choice = default_index  # chosen heuristic (index) for Black in Computer vs Computer
    computer_functions = {}       # chess.WHITE / chess.BLACK -> function that picks a move
    side_names = {}               # chess.WHITE / chess.BLACK -> name of the heuristic used
    next_move_time = 0            # Computer vs Computer: earliest time of the next move (ms)
    # <<< END NEW <<<
    game_title = ""
    game_details = []
    running = True

    # >>> CHANGE 3 (no more freezing): variables for the background thinking <<<
    clock = pygame.time.Clock()   # used to limit the loop to 60 frames per second
    ai_thread = None              # the thinking thread (None = AI is not thinking)
    ai_result = None              # where the thread leaves its answer
    # <<< END CHANGE 3 <<<

    while running:
        # ---------------- EVENTS ----------------
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue

            # Fullscreen: press F or F11 (works in every state)
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_f, pygame.K_F11):
                toggle_fullscreen()
                continue

            # >>> NEW (modes): ESC goes back to the menu from setup, a game or game over <<<
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE and game_state != "MENU":
                game_state = "MENU"
                selected_square = None
                ai_thread = None          # forget a running search; its answer is simply never used
                continue
            # <<< END NEW <<<

            # >>> NEW (modes): MENU state - choose the game mode <<<
            if game_state == "MENU":
                chosen = None
                if event.type == pygame.MOUSEBUTTONDOWN:
                    layout = menu_layout()
                    if layout["pvc"].collidepoint(event.pos):
                        chosen = "PVC"
                    elif layout["cvc"].collidepoint(event.pos):
                        chosen = "CVC"
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_1:
                        chosen = "PVC"
                    elif event.key == pygame.K_2:
                        chosen = "CVC"

                if chosen == "PVC":
                    # Player vs Computer: the computer (Black) uses the default heuristic
                    mode = "PVC"
                    computer_functions = {COMPUTER_COLOR: make_computer(names_list[default_index])}
                    side_names = {COMPUTER_COLOR: names_list[default_index]}
                    next_move_time = 0
                    board.reset()
                    selected_square = None
                    game_state = "PLAYING"
                elif chosen == "CVC":
                    mode = "CVC"
                    game_state = "SETUP"

            # SETUP state - choose a heuristic for each side (Computer vs Computer only)
            elif game_state == "SETUP":
                start_now = False
                layout = setup_layout(len(names_list))

                if event.type == pygame.MOUSEBUTTONDOWN:
                    white_clicked = index_at(layout["white"], event.pos)
                    black_clicked = index_at(layout["black"], event.pos)
                    if white_clicked is not None:
                        white_choice = white_clicked
                    elif black_clicked is not None:
                        black_choice = black_clicked
                    elif layout["start"].collidepoint(event.pos):
                        start_now = True
                    elif layout["back"].collidepoint(event.pos):
                        game_state = "MENU"
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                    start_now = True

                if start_now:
                    white_name = names_list[white_choice]
                    black_name = names_list[black_choice]
                    computer_functions = {chess.WHITE: make_computer(white_name),
                                          chess.BLACK: make_computer(black_name)}
                    side_names = {chess.WHITE: white_name, chess.BLACK: black_name}
                    board.reset()
                    selected_square = None
                    next_move_time = pygame.time.get_ticks() + MOVE_DELAY_MS
                    game_state = "PLAYING"
            # <<< END NEW <<<

            elif game_state == "PLAYING":
                # Clicks only count in Player vs Computer, on the human's turn
                if (mode == "PVC" and event.type == pygame.MOUSEBUTTONDOWN
                        and board.turn == PLAYER_COLOR):
                    clicked_square = pixel_to_square(*event.pos)
                    selected_square = handle_board_click(board, selected_square, clicked_square)

                    if is_finished(board, mode):
                        game_title, game_details = get_game_over_message(board, mode, side_names)
                        game_state = "GAMEOVER"

            elif game_state == "GAMEOVER":
                # SPACE = play again with the same settings (ESC, handled above, = menu)
                if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                    board.reset()
                    selected_square = None
                    next_move_time = pygame.time.get_ticks() + MOVE_DELAY_MS
                    game_state = "PLAYING"

        # ---------------- DRAWING ----------------
        # >>> NEW (modes): in Computer vs Computer BOTH sides are played by the computer <<<
        computer_to_move = (game_state == "PLAYING" and
                            (mode == "CVC" or board.turn == COMPUTER_COLOR))
        # <<< END NEW <<<

        if game_state == "MENU":
            draw_menu()

        elif game_state == "SETUP":
            draw_setup(heuristic_info, white_choice, black_choice)

        elif game_state == "PLAYING":
            draw_board()
            draw_last_move_highlight(board)
            draw_check_highlight(board)
            draw_selection_highlight(selected_square)
            draw_pieces(board)
            draw_move_hints(board, selected_square)
            if computer_to_move:
                if mode == "PVC":
                    draw_status("Computer is thinking...")
                else:
                    side = "White" if board.turn == chess.WHITE else "Black"
                    draw_status(f"{side} ({side_names[board.turn]}) is thinking...")

        elif game_state == "GAMEOVER":
            draw_board()
            draw_pieces(board)

            # Dark transparent overlay
            overlay = pygame.Surface((WIDTH, HEIGHT))
            overlay.set_alpha(180)
            overlay.fill(BLACK)
            screen.blit(overlay, (0, 0))

            if game_details:                       # NEW (modes): Computer vs Computer shows both heuristics
                draw_text_centered(game_title, title_font, GOLD, -110)
                draw_text_centered(game_details[0], status_font, WHITE, -30)
                draw_text_centered(game_details[1], status_font, WHITE, 20)
                draw_text_centered("Press SPACE to play again", msg_font, WHITE, 110)
                draw_text_centered("ESC = back to menu", status_font, LIGHT_SQUARE, 170)
            else:
                draw_text_centered(game_title, title_font, GOLD, -50)
                draw_text_centered("Press SPACE to play again", msg_font, WHITE, 50)
                draw_text_centered("ESC = back to menu", status_font, LIGHT_SQUARE, 110)

        pygame.display.flip()

        # ---------------- COMPUTER'S TURN ----------------
        # >>> CHANGE 4 (no more freezing): start the thread, then collect its answer later <<<
        # OLD: the AI was called here and the whole loop waited for it (window frozen).
        # NEW: the loop never waits. Every frame we only check on the thread.
        now = pygame.time.get_ticks()

        if computer_to_move and ai_thread is None and now >= next_move_time:
            # A computer has to move and none is thinking yet -> start it.
            # NEW (modes): computer_functions[board.turn] is the function of the side to move
            ai_thread, ai_result = start_thinking(board, computer_functions[board.turn])

        elif ai_thread is not None and not ai_thread.is_alive():
            # The AI has finished thinking -> play its move on the real board
            push_computer_move(board, ai_result["move"])
            ai_thread = None
            selected_square = None
            next_move_time = now + (MOVE_DELAY_MS if mode == "CVC" else 0)   # NEW (modes)

            if is_finished(board, mode):
                game_title, game_details = get_game_over_message(board, mode, side_names)
                game_state = "GAMEOVER"
        # <<< END CHANGE 4 <<<

        # >>> CHANGE 5 (no more freezing): limit the speed of the loop <<<
        # Without this the loop runs as fast as possible and takes CPU time away
        # from the thinking thread. 60 frames per second is plenty.
        clock.tick(60)
        # <<< END CHANGE 5 <<<

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    print("This file is a module. Start the game by running:  python game/ai.py")
