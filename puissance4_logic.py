   

import time
from dataclasses import dataclass

ROWS, COLS = 6, 7
SIZE = ROWS * COLS
EMPTY, RED, YELLOW = 0, 1, 2           
WIN_SCORE = 100_000
INF = float("inf")
MOVE_ORDER = (3, 2, 4, 1, 5, 0, 6)     
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))


def opponent(player):
    return YELLOW if player == RED else RED



def _build_windows():
    windows = []
    for r in range(ROWS):
        for c in range(COLS):
            for dr, dc in DIRECTIONS:
                if 0 <= r + 3 * dr < ROWS and 0 <= c + 3 * dc < COLS:
                    windows.append(tuple((r + i * dr) * COLS + c + i * dc
                                         for i in range(4)))
    return tuple(windows)


WINDOWS = _build_windows()


WEIGHTS = [0] * SIZE
for _w in WINDOWS:
    for _i in _w:
        WEIGHTS[_i] += 1
WEIGHTS = tuple(WEIGHTS)
CENTER = tuple(r * COLS + 3 for r in range(ROWS))     



class Board:
    
    __slots__ = ("cells", "heights", "nb")

    def __init__(self):
        self.cells = [EMPTY] * SIZE
        self.heights = [0] * COLS      
        self.nb = 0               

    def copy(self):
        b = Board.__new__(Board)
        b.cells = self.cells[:]
        b.heights = self.heights[:]
        b.nb = self.nb
        return b

    def get(self, r, c):
        return self.cells[r * COLS + c]

    def can_play(self, col):
        return 0 <= col < COLS and self.heights[col] < ROWS

    def valid_moves(self):
        h = self.heights
        return [c for c in MOVE_ORDER if h[c] < ROWS]

    def drop(self, col, player):
        
        r = ROWS - 1 - self.heights[col]
        self.cells[r * COLS + col] = player
        self.heights[col] += 1
        self.nb += 1
        return r

    def undo(self, col):
        
        self.heights[col] -= 1
        self.cells[(ROWS - 1 - self.heights[col]) * COLS + col] = EMPTY
        self.nb -= 1

    def is_full(self):
        return self.nb == SIZE

    def winning_line(self, r, c, player):
    
        cells = self.cells
        for dr, dc in DIRECTIONS:
            line = [(r, c)]
            for s in (1, -1):
                rr, cc = r + s * dr, c + s * dc
                while (0 <= rr < ROWS and 0 <= cc < COLS
                       and cells[rr * COLS + cc] == player):
                    line.append((rr, cc))
                    rr += s * dr
                    cc += s * dc
            if len(line) >= 4:
                return line
        return None



class Game:
    

    def __init__(self):
        self.new()

    def new(self):
        self.board = Board()
        self.turn = RED
        self.over = False
        self.winner = None             
        self.win_cells = []

    def play(self, col):
        
        if self.over or not self.board.can_play(col):
            return False
        r = self.board.drop(col, self.turn)
        line = self.board.winning_line(r, col, self.turn)
        if line:
            self.over, self.winner, self.win_cells = True, self.turn, line
        elif self.board.is_full():
            self.over = True           
        else:
            self.turn = opponent(self.turn)
        return True

def eval_a(cells, me):
    
    opp = opponent(me)
    s = 0
    for i in range(SIZE):
        v = cells[i]
        if v == me:
            s += WEIGHTS[i]
        elif v == opp:
            s -= WEIGHTS[i]
    return s


def eval_b(cells, me):
    
    opp = opponent(me)
    s = 0
    for w in WINDOWS:
        vals = [cells[i] for i in w]
        m, o = vals.count(me), vals.count(opp)
        if m and o:
            continue
        if m == 3:
            s += 5
        elif m == 2:
            s += 2
        elif o == 3:
            s -= 5
        elif o == 2:
            s -= 2
    for i in CENTER:
        if cells[i] == me:
            s += 3
        elif cells[i] == opp:
            s -= 3
    return s


def eval_c(cells, me):
    seen = set()
    red_view = 0
    for w in WINDOWS:
        vals = [cells[i] for i in w]
        for p in (RED, YELLOW):
            if vals.count(p) == 3 and vals.count(opponent(p)) == 0:
                idx = w[vals.index(EMPTY)]
                if (idx, p) in seen:
                    continue
                if idx + COLS >= SIZE or cells[idx + COLS] != EMPTY:
                    continue           
                seen.add((idx, p))
                odd = (ROWS - idx // COLS) % 2 == 1
                if p == RED:
                    red_view += 50 if odd else 10
                else:
                    red_view -= 10 if odd else 50
    return eval_b(cells, me) + (red_view if me == RED else -red_view)


HEURISTICS = {"A": eval_a, "B": eval_b, "C": eval_c}
HEURISTIC_LABELS = {"A": "A - Poids positionnels",
                    "B": "B - Score par fenêtre",
                    "C": "C - Menaces et parité"}
ALGORITHMS = {"minmax": "MinMax",
              "negamax": "Negamax",
              "beta": "Élagage bêta",
              "alphabeta": "Alpha-Bêta"}



class SearchCancelled(Exception):
    pass


@dataclass
class SearchResult:
    col: int
    value: float
    nodes: int
    seconds: float


class AI:
  

    def __init__(self, player, depth=4, algo="alphabeta", heuristic="B"):
        if algo not in ALGORITHMS:
            raise ValueError(f"algorithme inconnu : {algo}")
        self.me = player
        self.opp = opponent(player)
        self.depth = max(1, int(depth))
        self.algo = algo
        self.heuristic = heuristic
        self.h = HEURISTICS[heuristic]
        self.nodes = 0
        self._cancel = False

    def cancel(self):
        
        self._cancel = True

    
    def best_move(self, board):
       
        b = board.copy()
        self.nodes = 0
        t0 = time.perf_counter()
        best_val, best_col = -INF, None
        d = self.depth - 1
        try:
            for col in b.valid_moves():
                r = b.drop(col, self.me)
                last = (r, col, self.me)
                if self.algo == "minmax":
                    v = self._min(b, d, last)
                elif self.algo == "negamax":
                    v = -self._negamax(b, d, self.opp, last)
                elif self.algo == "beta":
                    v = -self._beta(b, d, self.opp, last, -best_val)
                else:                
                    v = -self._alphabeta(b, d, self.opp, last, -INF, -best_val)
                b.undo(col)
                if v > best_val:       
                    best_val, best_col = v, col
        except SearchCancelled:
            return None
        return SearchResult(best_col, best_val, self.nodes,
                            time.perf_counter() - t0)

    
    def _terminal(self, b, depth, last, pov):
     
        self.nodes += 1
        if self._cancel:
            raise SearchCancelled
        r, c, p = last                 
        if b.winning_line(r, c, p):   
            return (WIN_SCORE + depth) if p == pov else -(WIN_SCORE + depth)
        if b.nb == SIZE:
            return 0                   
        if depth == 0:
            return self.h(b.cells, pov)
        return None

    
    def _max(self, b, depth, last):    
        t = self._terminal(b, depth, last, self.me)
        if t is not None:
            return t
        m = -INF
        for c in b.valid_moves():
            r = b.drop(c, self.me)
            v = self._min(b, depth - 1, (r, c, self.me))
            b.undo(c)
            if v > m:
                m = v
        return m

    def _min(self, b, depth, last):    
        t = self._terminal(b, depth, last, self.me)
        if t is not None:
            return t
        m = INF
        for c in b.valid_moves():
            r = b.drop(c, self.opp)
            v = self._max(b, depth - 1, (r, c, self.opp))
            b.undo(c)
            if v < m:
                m = v
    
    def _negamax(self, b, depth, player, last):
        t = self._terminal(b, depth, last, player)
        if t is not None:
            return t
        m = -INF
        for c in b.valid_moves():
            r = b.drop(c, player)
            v = -self._negamax(b, depth - 1, opponent(player), (r, c, player))
            b.undo(c)
            if v > m:
                m = v
        return m

    
    def _beta(self, b, depth, player, last, beta):
        t = self._terminal(b, depth, last, player)
        if t is not None:
            return t
        m = -INF
        for c in b.valid_moves():
            if m >= beta:             
                break
            r = b.drop(c, player)
            v = -self._beta(b, depth - 1, opponent(player), (r, c, player), -m)
            b.undo(c)
            if v > m:
                m = v
        return m

    # ---- 4. Alpha-bêta : fenêtre (alpha, beta) retournée à chaque niveau (§2.5)
    def _alphabeta(self, b, depth, player, last, alpha, beta):
        t = self._terminal(b, depth, last, player)
        if t is not None:
            return t
        m = alpha
        for c in b.valid_moves():
            if m >= beta:              # coupure
                break
            r = b.drop(c, player)
            v = -self._alphabeta(b, depth - 1, opponent(player),
                                 (r, c, player), -beta, -m)
            b.undo(c)
            if v > m:
                m = v
        return m


# ---------------------------------------------------------------- Démo
def _benchmark(depth=5, heuristic="B"):
    
    g = Game()
    for col in (3, 3, 2, 4, 2, 2):     # petite ouverture
        g.play(col)
    print(f"Profondeur {depth}, heuristique {heuristic}, "
          f"joueur {'Rouge' if g.turn == RED else 'Jaune'} à jouer")
    print(f"{'algorithme':<14}{'coup':>5}{'valeur':>8}{'nœuds':>12}{'temps':>9}")
    for key, name in ALGORITHMS.items():
        res = AI(g.turn, depth, key, heuristic).best_move(g.board)
        print(f"{name:<14}{res.col:>5}{res.value:>8}{res.nodes:>12,}"
              f"{res.seconds:>8.2f}s")


if __name__ == "__main__":
    _benchmark()