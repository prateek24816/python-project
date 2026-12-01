"""
ai.py  -  the computer player for our chess game.

RUN THE GAME WITH:   python game/ai.py

The game has two modes (chosen in the start menu):
  * Player vs Computer      you = White, computer = Black
  * Computer vs Computer    you choose a heuristic for each side and watch

How the computer thinks (Unit 6 - Application to Games):
  1. GAME TREE      every legal move leads to a new position; every reply to
                    that leads to more positions ... this is the game tree.
  2. MIN-MAX        White tries to MAXIMISE the score, Black tries to MINIMISE
                    it. The computer looks a few moves ahead and assumes the
                    opponent answers with the best move.
  3. ALPHA-BETA     skips branches that can no longer change the final choice,
                    so the same answer is found while looking at far fewer
                    positions.
  Plus ideas from Unit 1 (Heuristic Search):
  4. HEURISTIC      the evaluation function estimates how good a position is,
     EVALUATION     because we cannot search to the end of the game. The
                    evaluation functions are in heuristics.py - several can be
                    registered there and each side can use a different one.
  5. MOVE ORDERING  promising moves are tried first ("best first"), which makes
                    alpha-beta prune much more: the move the table remembers,
                    captures (biggest victim by smallest attacker first), then
                    "killer" moves and the "history" of quiet moves that
                    caused cut-offs before.
  6. ITERATIVE      search depth 1, then 2, then 3 ... until the time limit, and
     DEEPENING      always keep the best move of the last finished depth (or of
                    the unfinished depth, if it already found something better).
  7. QUIESCENCE     at the end of the search we keep looking at captures only,
                    so the computer does not stop in the middle of an exchange.
  8. TRANSPOSITION  positions we already searched are remembered, so the same
     TABLE          position reached by a different move order is not searched
                    again.
  9. SMARTER        PVS: after the first (best-looking) move, the others are only
     PRUNING        checked "is it better than what we have?" with a tiny
                    window. LMR: late, boring moves are searched a bit shallower.
                    NULL MOVE: if even passing the turn is good enough for us,
                    we skip the whole branch.

Scores are always from WHITE's point of view (+ = good for White,
- = good for Black). Units are "centipawns": 100 = the value of one pawn.
"""

import random
import time
from operator import itemgetter

# chess_game must be imported BEFORE chess: it sets up the bundled libraries.
import chess_game
import chess
import chess.polyglot

# The evaluation functions live in heuristics.py
import heuristics


# =====================================================================
# SETTINGS  (change these to make the computer weaker or stronger)
# =====================================================================

MAX_DEPTH = 4          # look at most this many half-moves (plies) ahead
TIME_LIMIT = 3.0       # seconds the computer may think per move
MATE_SCORE = 100000    # value of a checkmate (much bigger than any material)
INFINITY = 10 ** 9

MAX_TT_ENTRIES = 200_000   # size of the transposition table
MAX_Q_DEPTH = 6            # captures-only search stops after this many extra plies
MAX_PLY = 64               # killer moves are remembered for this many plies
MATE_LIMIT = MATE_SCORE - 200      # scores beyond this mean "forced mate"

# Transposition table entry types
TT_EXACT = 0
TT_LOWER = 1   # score >= beta (the real value is at least this)
TT_UPPER = 2   # score <= alpha (the real value is at most this)

# Piece values as a list, so PIECE_VALUE_LIST[chess.KNIGHT] is quick to read
PIECE_VALUE_LIST = [0] * 7
for _piece_type, _value in heuristics.PIECE_VALUES.items():
    PIECE_VALUE_LIST[_piece_type] = _value

NULL_MOVE = chess.Move.null()          # "pass the turn"
NO_KILLERS = (None, None)

# A cheap, unique key for a position. (The polyglot zobrist hash works too, but
# is slower. This is the same information python-chess uses to spot repeats.)
if hasattr(chess.Board, "_transposition_key"):
    def position_key(board):
        return hash(board._transposition_key())
else:
    position_key = chess.polyglot.zobrist_hash


class SearchTimeout(Exception):
    """Raised inside the search when the thinking time is over."""


# =====================================================================
# THE SEARCH  (min-max + alpha-beta + the speed-ups listed above)
# =====================================================================

class Searcher:
    """Holds the clock, node counter, tables and heuristic for one turn."""

    def __init__(self, time_limit, evaluate):
        self.deadline = time.perf_counter() + time_limit
        self.nodes = 0
        self.evaluate = evaluate
        self.tt = {}                                   # position key -> (depth, type, score, best move)
        self.killers = [[None, None] for _ in range(MAX_PLY)]
        self.history = [[0] * 4096, [0] * 4096]        # [colour][from * 64 + to] -> how useful
        self.root_best = None                          # best fully searched root move so far

    def tick(self):
        """Count one position; every 256 positions check the clock."""
        self.nodes += 1
        if (self.nodes & 255) == 0 and time.perf_counter() > self.deadline:
            raise SearchTimeout

    # -------------------------------------------------------------
    # MOVE ORDERING: higher score = look at the move earlier
    # -------------------------------------------------------------
    def order(self, board, moves, ply, tt_move=None, only_captures=False):
        """Sort moves best-looking first. Under-promotions are skipped (always queen)."""
        killers = self.killers[ply] if ply < MAX_PLY else NO_KILLERS
        history = self.history[board.turn]
        en_passant = board.ep_square
        piece_type_at = board.piece_type_at
        scored = []

        for move in moves:
            promotion = move.promotion
            if promotion and promotion != chess.QUEEN:
                continue

            if move == tt_move:                        # best move found here before
                scored.append((10_000_000, move))
                continue

            to_square = move.to_square
            victim = piece_type_at(to_square)
            if victim is None and to_square == en_passant and piece_type_at(move.from_square) == chess.PAWN:
                victim = chess.PAWN                    # en passant captures a pawn

            if victim is not None:                     # capture: big victim, small attacker first
                score = 1_000_000 + 10 * PIECE_VALUE_LIST[victim] - PIECE_VALUE_LIST[piece_type_at(move.from_square)]
                if promotion:
                    score += 900
            elif promotion:                            # quiet promotion to a queen
                score = 1_000_900
            elif only_captures:
                continue
            elif move == killers[0]:                   # quiet moves that caused cut-offs before
                score = 900_000
            elif move == killers[1]:
                score = 800_000
            else:
                score = history[move.from_square * 64 + to_square]

            scored.append((score, move))

        scored.sort(key=itemgetter(0), reverse=True)
        return [move for _score, move in scored]

    def capture_moves(self, board):
        """All legal captures, plus quiet queen promotions of the side to move."""
        candidates = list(board.generate_legal_captures())
        seventh = chess.BB_RANK_7 if board.turn == chess.WHITE else chess.BB_RANK_2
        if board.pawns & board.occupied_co[board.turn] & seventh:       # only then can a pawn promote
            for move in board.legal_moves:
                if move.promotion == chess.QUEEN and not board.is_capture(move):
                    candidates.append(move)
        return candidates

    # -------------------------------------------------------------
    # TRANSPOSITION TABLE
    # -------------------------------------------------------------
    def store_tt(self, key, depth, kind, score, best_move, ply):
        # Mate scores are stored relative to the position, not to the root
        if score > MATE_LIMIT:
            score += ply
        elif score < -MATE_LIMIT:
            score -= ply

        existing = self.tt.get(key)
        if existing is None or depth >= existing[0]:
            if len(self.tt) >= MAX_TT_ENTRIES:
                self.tt.clear()
            self.tt[key] = (depth, kind, score, best_move)

    def probe_tt(self, key, depth, alpha, beta, ply):
        """Return (score, move). The score is None unless the table can answer right away."""
        entry = self.tt.get(key)
        if entry is None:
            return None, None

        tt_depth, kind, score, tt_move = entry
        if score > MATE_LIMIT:
            score -= ply
        elif score < -MATE_LIMIT:
            score += ply

        if tt_depth >= depth:
            if kind == TT_EXACT:
                return score, tt_move
            if kind == TT_LOWER and score >= beta:
                return score, tt_move
            if kind == TT_UPPER and score <= alpha:
                return score, tt_move

        return None, tt_move

    # -------------------------------------------------------------
    # QUIESCENCE: captures (and check evasions) so we never stop mid-tactic
    # -------------------------------------------------------------
    def quiescence(self, board, alpha, beta, maximizing, ply, q_depth=0):
        self.tick()
        in_check = board.is_check()

        # "Standing pat" (doing nothing) is not allowed while in check
        if not in_check:
            stand_pat = self.evaluate(board)
            if maximizing:
                if stand_pat >= beta:
                    return stand_pat
                if stand_pat > alpha:
                    alpha = stand_pat
            else:
                if stand_pat <= alpha:
                    return stand_pat
                if stand_pat < beta:
                    beta = stand_pat

            if q_depth >= MAX_Q_DEPTH:
                return stand_pat

            moves = self.order(board, self.capture_moves(board), ply, only_captures=True)
        else:
            moves = self.order(board, board.legal_moves, ply)
            if not moves:                               # in check and no legal move = checkmate
                return -(MATE_SCORE - ply) if maximizing else (MATE_SCORE - ply)

        if maximizing:
            best = -INFINITY if in_check else stand_pat
            for move in moves:
                board.push(move)
                score = self.quiescence(board, alpha, beta, False, ply + 1, q_depth + 1)
                board.pop()
                if score > best:
                    best = score
                if best > alpha:
                    alpha = best
                if alpha >= beta:
                    break
            return best
        else:
            best = INFINITY if in_check else stand_pat
            for move in moves:
                board.push(move)
                score = self.quiescence(board, alpha, beta, True, ply + 1, q_depth + 1)
                board.pop()
                if score < best:
                    best = score
                if best < beta:
                    beta = best
                if alpha >= beta:
                    break
            return best

    # -------------------------------------------------------------
    # THE MIN-MAX SEARCH WITH ALPHA-BETA PRUNING
    # -------------------------------------------------------------
    def minimax(self, board, depth, alpha, beta, maximizing, ply, null_ok=True):
        self.tick()

        # Draws first (cheap checks, before generating moves)
        if board.halfmove_clock >= 100 or board.is_insufficient_material():
            return 0
        if board.halfmove_clock >= 4 and board.is_repetition(2):
            return 0

        key = position_key(board)
        tt_score, tt_move = self.probe_tt(key, depth, alpha, beta, ply)
        if tt_score is not None:
            return tt_score

        if depth == 0:
            # A side with only a king left might be stalemated: quiescence would miss that
            if not (board.occupied_co[board.turn] & ~board.kings) and not any(True for _ in board.legal_moves):
                if board.is_check():
                    return -(MATE_SCORE - ply) if maximizing else (MATE_SCORE - ply)
                return 0
            return self.quiescence(board, alpha, beta, maximizing, ply)

        legal_moves = list(board.legal_moves)
        if not legal_moves:
            if board.is_check():
                return -(MATE_SCORE - ply) if maximizing else (MATE_SCORE - ply)
            return 0                                    # stalemate

        in_check = board.is_check()

        # ---- NULL MOVE: if even passing the turn is good enough, skip this branch ----
        # (not when in check, and not when only king + pawns are left: zugzwang danger)
        if (null_ok and depth >= 3 and not in_check and ply > 0
                and board.occupied_co[board.turn] & ~(board.kings | board.pawns)):
            board.push(NULL_MOVE)
            if maximizing:
                score = self.minimax(board, depth - 3, beta - 1, beta, False, ply + 1, False)
            else:
                score = self.minimax(board, depth - 3, alpha, alpha + 1, True, ply + 1, False)
            board.pop()
            if maximizing and score >= beta:
                return beta
            if not maximizing and score <= alpha:
                return alpha

        original_alpha, original_beta = alpha, beta
        moves = self.order(board, legal_moves, ply, tt_move)
        best_move = moves[0]
        killers = self.killers[ply] if ply < MAX_PLY else None
        can_reduce = depth >= 3 and not in_check

        best = -INFINITY if maximizing else INFINITY
        for index, move in enumerate(moves):
            # ---- LMR: late quiet moves are searched one or two plies shallower ----
            reduction = 0
            if (can_reduce and index >= 3 and not move.promotion and not board.is_capture(move)
                    and (killers is None or (move != killers[0] and move != killers[1]))):
                reduction = 1 if index < 8 else 2

            board.push(move)
            if reduction and board.is_check():          # never reduce a move that gives check
                reduction = 0

            if index == 0:
                score = self.minimax(board, depth - 1, alpha, beta, not maximizing, ply + 1)
            elif maximizing:
                # PVS: first just ask "is it better than alpha?" with a window of size 1
                score = self.minimax(board, depth - 1 - reduction, alpha, alpha + 1, False, ply + 1)
                if score > alpha and (reduction or score < beta):
                    score = self.minimax(board, depth - 1, alpha, beta, False, ply + 1)   # it is: search properly
            else:
                score = self.minimax(board, depth - 1 - reduction, beta - 1, beta, True, ply + 1)
                if score < beta and (reduction or score > alpha):
                    score = self.minimax(board, depth - 1, alpha, beta, True, ply + 1)
            board.pop()

            if maximizing:
                if score > best:
                    best, best_move = score, move
                if best > alpha:
                    alpha = best
            else:
                if score < best:
                    best, best_move = score, move
                if best < beta:
                    beta = best

            if alpha >= beta:                           # cut-off
                if not move.promotion and not board.is_capture(move):
                    # remember this quiet move: it is a good one to try early elsewhere
                    if killers is not None and killers[0] != move:
                        killers[1] = killers[0]
                        killers[0] = move
                    self.history[board.turn][move.from_square * 64 + move.to_square] += depth * depth
                break

        if best <= original_alpha:
            kind = TT_UPPER
        elif best >= original_beta:
            kind = TT_LOWER
        else:
            kind = TT_EXACT
        self.store_tt(key, depth, kind, best, best_move, ply)

        return best

    # -------------------------------------------------------------
    # ONE COMPLETE SEARCH TO A FIXED DEPTH
    # -------------------------------------------------------------
    def search_root(self, board, depth, root_moves):
        """Try every move of the side to move; return (best_move, best_score)."""
        maximizing = (board.turn == chess.WHITE)
        best_move = None
        best_score = -INFINITY if maximizing else INFINITY
        alpha, beta = -INFINITY, INFINITY
        self.root_best = None

        for move in root_moves:
            board.push(move)
            score = self.minimax(board, depth - 1, alpha, beta, not maximizing, 1)
            board.pop()

            if maximizing and score > best_score:
                best_move, best_score = move, score
                alpha = max(alpha, score)
            elif not maximizing and score < best_score:
                best_move, best_score = move, score
                beta = min(beta, score)

            # Every move finished so far is fully searched, so this is a safe fallback
            self.root_best = (best_move, best_score)

        return best_move, best_score


# =====================================================================
# THE FUNCTIONS THE GAME CALLS
# =====================================================================

def choose_move(board, heuristic_name=None):
    """
    Pick a move for the side to move (iterative deepening), judging positions
    with the heuristic called heuristic_name (see heuristics.py).
    Returns a chess.Move.
    """
    if heuristic_name is None:
        heuristic_name = heuristics.get_default_name()

    searcher = Searcher(TIME_LIMIT, heuristics.get_function(heuristic_name))
    working_board = board.copy()               # (keeps the game history, so repeats are noticed)

    legal = list(working_board.legal_moves)
    best_move = None
    best_score = 0
    reached = 0

    if len(legal) == 1:                        # only one move: no need to think
        best_move = legal[0]
    else:
        random.shuffle(legal)                  # variety between equal moves
        root_moves = searcher.order(working_board, legal, 0)

        for depth in range(1, MAX_DEPTH + 1):
            try:
                move, score = searcher.search_root(working_board, depth, root_moves)
            except SearchTimeout:
                # Out of time in the middle of a depth. The moves finished so far
                # were searched first-best-first, so their best is still a good
                # answer (the board is left half-played, but we do not use it again).
                if best_move is not None and searcher.root_best and searcher.root_best[0] is not None:
                    best_move, best_score = searcher.root_best
                break

            best_move, best_score = move, score
            reached = depth

            # Try the best move first at the next depth
            root_moves.remove(best_move)
            root_moves.insert(0, best_move)

            if abs(score) >= MATE_LIMIT:       # forced checkmate found, no need to look deeper
                break

        if best_move is None:                  # (only if even depth 1 timed out)
            best_move = root_moves[0]

    if abs(best_score) >= MATE_LIMIT:
        shown = "checkmate found"
    elif len(legal) == 1:
        shown = "only move"
    else:
        shown = f"score {best_score / 100:+.2f}"
    side = "White" if board.turn == chess.WHITE else "Black"
    print(f"{side} [{heuristic_name}]: {board.san(best_move)}   (depth {reached}, {searcher.nodes} positions, {shown})")
    return best_move


def make_computer(heuristic_name):
    """Return a function  board -> move  that plays using the given heuristic."""
    def computer(board):
        return choose_move(board, heuristic_name)
    return computer


# =====================================================================
# START THE GAME
# =====================================================================

if __name__ == "__main__":
    chess_game.run_game(make_computer,
                        heuristics.get_info(),
                        heuristics.get_default_name())
