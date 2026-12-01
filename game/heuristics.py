"""
heuristics.py  -  every evaluation function (heuristic) the computer can use.

A heuristic takes a chess.Board and returns ONE number:
    score = how good the position is for WHITE, in centipawns (100 = one pawn)
    + means good for White, - means good for Black, 0 means equal.
(Black's moves are chosen by minimising this score, so one function is enough
 for both sides.)

-------------------------------------------------------------------------
HOW TO ADD A HEURISTIC  (nothing else in the project has to change)
-------------------------------------------------------------------------
1. Write a function that takes the board and returns a number.
2. Put   @heuristic("Name", "One line that says what it does")   above it.

        @heuristic("Pawn Counter", "Only counts pawns")
        def pawn_counter(board):
            white = len(board.pieces(chess.PAWN, chess.WHITE))
            black = len(board.pieces(chess.PAWN, chess.BLACK))
            return 100 * (white - black)

It now appears in the Computer-vs-Computer menu by itself.

HOW TO REMOVE ONE:  delete its function (or put a  #  in front of its
@heuristic line). It disappears from the menu.

The order of the menu is the order of the functions in this file.
"""

import helper

# Make sure the libraries are available BEFORE importing them
helper.first_run_setup()

import chess


# =====================================================================
# THE REGISTRY  (you normally never need to touch this part)
# =====================================================================

HEURISTICS = {}                       # name -> {"function": ..., "description": ...}
DEFAULT_NAME = "Material + Position"  # used for the computer in Player vs Computer


def heuristic(name, description):
    """Decorator that adds a function to the list of available heuristics."""
    def register(function):
        HEURISTICS[name] = {"function": function, "description": description}
        return function
    return register


def get_names():
    """Names of all heuristics, in the order they are written in this file."""
    return list(HEURISTICS)


def get_info():
    """List of (name, description) pairs, used to build the menu."""
    return [(name, HEURISTICS[name]["description"]) for name in HEURISTICS]


def get_function(name):
    """The evaluation function that belongs to a name."""
    return HEURISTICS[name]["function"]


def get_default_name():
    """DEFAULT_NAME, or the first heuristic if the default was removed."""
    return DEFAULT_NAME if DEFAULT_NAME in HEURISTICS else get_names()[0]


# =====================================================================
# SHARED DATA
# =====================================================================

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,         # kings are never captured, so no material value
}

# When the total value of the big pieces drops below this, it is an endgame.
ENDGAME_MATERIAL = 2600


def count_endgame(board):
    """True when most of the big pieces are gone (counts bits, no loop over the board)."""
    total = (PIECE_VALUES[chess.KNIGHT] * int(board.knights).bit_count()
             + PIECE_VALUES[chess.BISHOP] * int(board.bishops).bit_count()
             + PIECE_VALUES[chess.ROOK] * int(board.rooks).bit_count()
             + PIECE_VALUES[chess.QUEEN] * int(board.queens).bit_count())
    return total <= ENDGAME_MATERIAL


# =====================================================================
# HEURISTIC 1:  MATERIAL + POSITION  (piece-square tables)
# =====================================================================
# A small bonus/penalty for WHERE a piece stands.
# Written the way you see the board as White: first row = rank 8, last = rank 1.

PAWN_TABLE = [
     0,   0,   0,   0,   0,   0,   0,   0,
    50,  50,  50,  50,  50,  50,  50,  50,
    10,  10,  20,  30,  30,  20,  10,  10,
     5,   5,  10,  25,  25,  10,   5,   5,
     0,   0,   0,  20,  20,   0,   0,   0,
     5,  -5, -10,   0,   0, -10,  -5,   5,
     5,  10,  10, -20, -20,  10,  10,   5,
     0,   0,   0,   0,   0,   0,   0,   0,
]
KNIGHT_TABLE = [
   -50, -40, -30, -30, -30, -30, -40, -50,
   -40, -20,   0,   0,   0,   0, -20, -40,
   -30,   0,  10,  15,  15,  10,   0, -30,
   -30,   5,  15,  20,  20,  15,   5, -30,
   -30,   0,  15,  20,  20,  15,   0, -30,
   -30,   5,  10,  15,  15,  10,   5, -30,
   -40, -20,   0,   5,   5,   0, -20, -40,
   -50, -40, -30, -30, -30, -30, -40, -50,
]
BISHOP_TABLE = [
   -20, -10, -10, -10, -10, -10, -10, -20,
   -10,   0,   0,   0,   0,   0,   0, -10,
   -10,   0,   5,  10,  10,   5,   0, -10,
   -10,   5,   5,  10,  10,   5,   5, -10,
   -10,   0,  10,  10,  10,  10,   0, -10,
   -10,  10,  10,  10,  10,  10,  10, -10,
   -10,   5,   0,   0,   0,   0,   5, -10,
   -20, -10, -10, -10, -10, -10, -10, -20,
]
ROOK_TABLE = [
     0,   0,   0,   0,   0,   0,   0,   0,
     5,  10,  10,  10,  10,  10,  10,   5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
     0,   0,   0,   5,   5,   0,   0,   0,
]
QUEEN_TABLE = [
   -20, -10, -10,  -5,  -5, -10, -10, -20,
   -10,   0,   0,   0,   0,   0,   0, -10,
   -10,   0,   5,   5,   5,   5,   0, -10,
    -5,   0,   5,   5,   5,   5,   0,  -5,
     0,   0,   5,   5,   5,   5,   0,  -5,
   -10,   5,   5,   5,   5,   5,   0, -10,
   -10,   0,   5,   0,   0,   0,   0, -10,
   -20, -10, -10,  -5,  -5, -10, -10, -20,
]
KING_MIDDLE_TABLE = [      # early/middle game: hide the king behind pawns
   -30, -40, -40, -50, -50, -40, -40, -30,
   -30, -40, -40, -50, -50, -40, -40, -30,
   -30, -40, -40, -50, -50, -40, -40, -30,
   -30, -40, -40, -50, -50, -40, -40, -30,
   -20, -30, -30, -40, -40, -30, -30, -20,
   -10, -20, -20, -20, -20, -20, -20, -10,
    20,  20,   0,   0,   0,   0,  20,  20,
    20,  30,  10,   0,   0,  10,  30,  20,
]
KING_END_TABLE = [         # endgame: bring the king to the centre
   -50, -40, -30, -20, -20, -30, -40, -50,
   -30, -20, -10,   0,   0, -10, -20, -30,
   -30, -10,  20,  30,  30,  20, -10, -30,
   -30, -10,  30,  40,  40,  30, -10, -30,
   -30, -10,  30,  40,  40,  30, -10, -30,
   -30, -10,  20,  30,  30,  20, -10, -30,
   -30, -30,   0,   0,   0,   0, -30, -30,
   -50, -30, -30, -30, -30, -30, -30, -50,
]

PIECE_TABLES = {
    chess.PAWN: PAWN_TABLE,
    chess.KNIGHT: KNIGHT_TABLE,
    chess.BISHOP: BISHOP_TABLE,
    chess.ROOK: ROOK_TABLE,
    chess.QUEEN: QUEEN_TABLE,
}


# ---------------------------------------------------------------------
# Speed: the search calls the evaluation tens of thousands of times, so the
# tables below are built ONCE here and the heuristics only look numbers up.
# SQUARE_SCORE[color][piece_type][square] = piece value + piece-square bonus
# (White's tables are mirrored, exactly as before). Index with chess.WHITE /
# chess.BLACK (True = 1, False = 0).
# ---------------------------------------------------------------------
PIECE_ORDER = (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)


def _build_tables():
    black = {pt: [PIECE_VALUES[pt] + PIECE_TABLES[pt][sq] for sq in chess.SQUARES]
             for pt in PIECE_ORDER}
    white = {pt: [PIECE_VALUES[pt] + PIECE_TABLES[pt][chess.square_mirror(sq)] for sq in chess.SQUARES]
             for pt in PIECE_ORDER}
    king_middle = ([KING_MIDDLE_TABLE[sq] for sq in chess.SQUARES],
                   [KING_MIDDLE_TABLE[chess.square_mirror(sq)] for sq in chess.SQUARES])
    king_end = ([KING_END_TABLE[sq] for sq in chess.SQUARES],
                [KING_END_TABLE[chess.square_mirror(sq)] for sq in chess.SQUARES])
    return (black, white), king_middle, king_end


SQUARE_SCORE, KING_MIDDLE_SCORE, KING_END_SCORE = _build_tables()


@heuristic("Material + Position", "Piece values plus a bonus for good squares (centre, castled king).")
def material_and_position(board):
    endgame = count_endgame(board)
    king_tables = KING_END_SCORE if endgame else KING_MIDDLE_SCORE
    score = 0

    for color in (chess.WHITE, chess.BLACK):
        scores = SQUARE_SCORE[color]
        subtotal = 0
        for piece_type in PIECE_ORDER:
            mask = int(board.pieces_mask(piece_type, color))
            table = scores[piece_type]
            while mask:                              # walk over the set bits (= the pieces)
                low = mask & -mask
                subtotal += table[low.bit_length() - 1]
                mask ^= low

        king = board.king(color)
        if king is not None:
            subtotal += king_tables[color][king]

        score += subtotal if color == chess.WHITE else -subtotal

    return score


# =====================================================================
# HEURISTIC 2:  FULL BOARD EVALUATION
# =====================================================================
# Looks at the WHOLE board (both sides) and returns White minus Black.
# It does not depend on whose turn it is. Tactics such as hanging pieces are
# left to the search (quiescence), so this only judges quiet features:
#
#   1. MATERIAL + POSITION   piece values and piece-square tables (heuristic 1)
#   2. KING                  middlegame: safety (+ castled bonus)
#                            endgame:    mobility (free squares next to the king)
#   3. ATTACK / DEFENCE      small bonus for attacking enemy pieces and for
#                            pieces that are defended by a friend
#   4. PAWN STRUCTURE        doubled / isolated pawns are bad, passed pawns are good
#
# Everything is done with bitboards (one 64-bit number per set of squares), in
# ONE pass over the pieces. The scores are identical to the slower, step-by-step
# version, only much faster.

CASTLED_BONUS = 10        # king stands on g1/c1 (White) or g8/c8 (Black), middlegame only

ATTACK_BONUS = 4          # per enemy piece that one of our pieces attacks
DEFENDED_BONUS = 5        # per piece of ours that has at least one defender

KING_DENIED_PENALTY = 12  # middlegame: per square next to the king the enemy controls
KING_SHIELD_BONUS = 3     # middlegame: per own piece next to the king that is not attacked
KING_WEAK_PENALTY = 6     # middlegame: per own piece next to the king that is attacked
KING_FREE_BONUS = 10      # endgame:    per square next to the king that it can step on

DOUBLED_PAWN_PENALTY = 15   # per file that has more than one pawn of ours
ISOLATED_PAWN_PENALTY = 12  # per pawn with no friendly pawn on a neighbouring file
# bonus for a passed pawn, indexed by how many ranks it has advanced (0-7)
PASSED_PAWN_BONUS = [0, 5, 10, 20, 35, 60, 100, 0]

CASTLED_SQUARES = {
    chess.WHITE: (chess.G1, chess.C1),
    chess.BLACK: (chess.G8, chess.C8),
}


def _build_pawn_masks():
    file_mask = [chess.BB_FILES[chess.square_file(sq)] for sq in chess.SQUARES]
    neighbour_mask = []                       # the files left and right of the pawn
    for sq in chess.SQUARES:
        f = chess.square_file(sq)
        mask = 0
        if f > 0:
            mask |= chess.BB_FILES[f - 1]
        if f < 7:
            mask |= chess.BB_FILES[f + 1]
        neighbour_mask.append(mask)

    # squares in front of the pawn on its own and the neighbouring files
    passed_mask = {chess.WHITE: [], chess.BLACK: []}
    for sq in chess.SQUARES:
        f, r = chess.square_file(sq), chess.square_rank(sq)
        three_files = file_mask[sq] | neighbour_mask[sq]
        ahead_white = 0
        ahead_black = 0
        for rank in range(8):
            if rank > r:
                ahead_white |= chess.BB_RANKS[rank]
            if rank < r:
                ahead_black |= chess.BB_RANKS[rank]
        passed_mask[chess.WHITE].append(three_files & ahead_white)
        passed_mask[chess.BLACK].append(three_files & ahead_black)
    return file_mask, neighbour_mask, passed_mask


FILE_MASK, NEIGHBOUR_MASK, PASSED_MASK = _build_pawn_masks()


def king_square_counts(board, color, enemy_attacks):
    """
    Look at every square next to the king of 'color' and sort it into:
      free    the king can step there (empty and not attacked, or an enemy piece
              that is not defended, which the king can capture)
      denied  the king can NOT go there (attacked square, or a defended enemy piece)
      shield  an own piece standing there that the enemy is NOT attacking
      weak    an own piece standing there that the enemy IS attacking
    enemy_attacks is a bitmask of all squares the enemy attacks (including squares
    holding enemy pieces, which means those pieces are defended).
    A king on an edge or in a corner simply has fewer neighbours.
    """
    king = board.king(color)
    if king is None:
        return 0, 0, 0, 0

    around = chess.BB_KING_ATTACKS[king]
    own = int(board.occupied_co[color])
    not_own = ~own
    return ((around & not_own & ~enemy_attacks).bit_count(),     # free
            (around & not_own & enemy_attacks).bit_count(),      # denied
            (around & own & ~enemy_attacks).bit_count(),         # shield
            (around & own & enemy_attacks).bit_count())          # weak


def pawn_structure_score(board, color):
    """Pawn structure points for ONE side (positive = good for that side)."""
    my_pawns = int(board.pieces_mask(chess.PAWN, color))
    enemy_pawns = int(board.pieces_mask(chess.PAWN, not color))
    passed_masks = PASSED_MASK[color]

    score = 0
    doubled_files = 0
    mask = my_pawns
    while mask:
        low = mask & -mask
        square = low.bit_length() - 1
        mask ^= low

        # doubled: another pawn of ours on the same file (each file is punished once)
        same_file = my_pawns & FILE_MASK[square]
        if same_file & (same_file - 1):
            doubled_files |= 1 << (square & 7)

        # isolated: no friendly pawn on the left or right file
        if not (my_pawns & NEIGHBOUR_MASK[square]):
            score -= ISOLATED_PAWN_PENALTY

        # passed: no enemy pawn in front of it on its own or a neighbouring file
        if not (enemy_pawns & passed_masks[square]):
            rank = square >> 3
            score += PASSED_PAWN_BONUS[rank if color == chess.WHITE else 7 - rank]

    return score - DOUBLED_PAWN_PENALTY * doubled_files.bit_count()


@heuristic("Full Board",
           "Material, piece squares, king safety/activity, attacks and defence, pawn structure.")
def full_board(board):
    endgame = count_endgame(board)
    king_tables = KING_END_SCORE if endgame else KING_MIDDLE_SCORE
    kings = int(board.kings)

    subtotal = [0, 0]          # index 0 = Black, 1 = White (False / True)
    attacked_by = [0, 0]       # every square each side attacks
    defended = [0, 0]          # own pieces that have at least one defender

    # ---- ONE pass over the pieces of each side ----
    for color in (chess.BLACK, chess.WHITE):
        scores = SQUARE_SCORE[color]
        friends = int(board.occupied_co[color]) & ~kings
        enemies = int(board.occupied_co[not color]) & ~kings
        total = 0
        attacked = 0
        defends = 0

        for piece_type in PIECE_ORDER:
            mask = int(board.pieces_mask(piece_type, color))
            table = scores[piece_type]
            while mask:
                low = mask & -mask
                square = low.bit_length() - 1
                mask ^= low

                attacks = int(board.attacks_mask(square))
                attacked |= attacks
                defends |= attacks & friends
                total += table[square] + ATTACK_BONUS * (attacks & enemies).bit_count()

        king = board.king(color)
        if king is not None:
            around = chess.BB_KING_ATTACKS[king]
            attacked |= around
            defends |= around & friends
            total += king_tables[color][king]

        subtotal[color] = total
        attacked_by[color] = attacked
        defended[color] = defends

    # ---- defence, king and pawns (they need both sides' attacks) ----
    score = 0
    for color in (chess.WHITE, chess.BLACK):
        total = subtotal[color] + DEFENDED_BONUS * defended[color].bit_count()

        free, denied, shield, weak = king_square_counts(board, color, attacked_by[not color])
        if endgame:
            total += KING_FREE_BONUS * free
        else:
            total += (KING_SHIELD_BONUS * shield - KING_WEAK_PENALTY * weak
                      - KING_DENIED_PENALTY * denied)
            if board.king(color) in CASTLED_SQUARES[color]:
                total += CASTLED_BONUS

        total += pawn_structure_score(board, color)
        score += total if color == chess.WHITE else -total

    return score