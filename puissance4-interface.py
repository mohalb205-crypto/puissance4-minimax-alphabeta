
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from puissance4_logic import (ALGORITHMS, COLS, EMPTY, HEURISTIC_LABELS, RED,
                              ROWS, WIN_SCORE, YELLOW, AI, Game)

CELL = 90
COLORS = {EMPTY: "#ffffff", RED: "#e53935", YELLOW: "#fdd835"}
NAMES = {RED: "Rouge", YELLOW: "Jaune"}
POLL_MS = 50


class Connect4App:
    def __init__(self, root):
        self.root = root
        root.title("Puissance 4 - MinMax / Negamax / Alpha-Bêta")
        root.resizable(False, False)

        self.game = Game()
        self.busy = False              # l'ordinateur réfléchit
        self.ai = None
        self.game_id = 0               # change à chaque partie : ignore les résultats périmés
        self.results = queue.Queue()

        self._build_controls()
        self.canvas = tk.Canvas(root, width=COLS * CELL, height=ROWS * CELL,
                                bg="#1e4fd8", highlightthickness=0)
        self.canvas.grid(row=1, column=0)
        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<Motion>", self.on_motion)
        self.canvas.bind("<Leave>", lambda e: self.draw())

        self.status = ttk.Label(root, text="", font=("Arial", 12, "bold"))
        self.status.grid(row=2, column=0, pady=4)
        self.info = ttk.Label(root, text="", font=("Arial", 9))
        self.info.grid(row=3, column=0, pady=(0, 6))

        # Changer le mode ou la couleur de l'ordinateur relance une partie
        # (sinon on pouvait bloquer le jeu : tour de l'IA sans qu'elle joue).
        self.mode.trace_add("write", lambda *_: self.new_game())
        self.ai_color.trace_add("write", lambda *_: self.new_game())
        self.new_game()

    # ------------------------------------------------------------ widgets
    def _build_controls(self):
        ctl = ttk.Frame(self.root, padding=6)
        ctl.grid(row=0, column=0, sticky="ew")

        self.mode = tk.StringVar(value="HC")
        self.ai_color = tk.StringVar(value="Jaune")
        self.algo = tk.StringVar(value=ALGORITHMS["alphabeta"])
        self.heur = tk.StringVar(value=HEURISTIC_LABELS["B"])
        self.depth = tk.IntVar(value=4)

        ttk.Label(ctl, text="Mode :").grid(row=0, column=0, sticky="w")
        ttk.Radiobutton(ctl, text="Humain vs Humain", variable=self.mode,
                        value="HH").grid(row=0, column=1, sticky="w")
        ttk.Radiobutton(ctl, text="Humain vs Ordinateur", variable=self.mode,
                        value="HC").grid(row=0, column=2, sticky="w")
        ttk.Label(ctl, text="Ordinateur :").grid(row=0, column=3, padx=(10, 0))
        ttk.Combobox(ctl, textvariable=self.ai_color, values=["Jaune", "Rouge"],
                     width=8, state="readonly").grid(row=0, column=4)

        ttk.Label(ctl, text="Algorithme :").grid(row=1, column=0, sticky="w")
        ttk.Combobox(ctl, textvariable=self.algo, values=list(ALGORITHMS.values()),
                     width=16, state="readonly").grid(row=1, column=1,
                                                      columnspan=2, sticky="w")
        ttk.Label(ctl, text="Profondeur :").grid(row=1, column=3, padx=(10, 0))
        ttk.Spinbox(ctl, from_=1, to=8, width=4,
                    textvariable=self.depth).grid(row=1, column=4)

        ttk.Label(ctl, text="Heuristique :").grid(row=2, column=0, sticky="w")
        ttk.Combobox(ctl, textvariable=self.heur,
                     values=list(HEURISTIC_LABELS.values()), width=22,
                     state="readonly").grid(row=2, column=1, columnspan=2,
                                            sticky="w")
        ttk.Button(ctl, text="Nouvelle partie",
                   command=self.new_game).grid(row=2, column=3, columnspan=2,
                                               padx=(10, 0))

    # ------------------------------------------------------------ réglages
    def _algo_key(self):
        return next(k for k, v in ALGORITHMS.items() if v == self.algo.get())

    def _heur_key(self):
        return next(k for k, v in HEURISTIC_LABELS.items() if v == self.heur.get())

    def _depth(self):
        try:
            d = int(self.depth.get())
        except (tk.TclError, ValueError):     # champ vide ou texte
            d = 4
        return max(1, min(8, d))

    def _ai_player(self):
        return YELLOW if self.ai_color.get() == "Jaune" else RED

    def is_ai_turn(self):
        return (self.mode.get() == "HC" and not self.game.over
                and self.game.turn == self._ai_player())

    # ------------------------------------------------------------ partie
    def new_game(self):
        if self.ai:                    # arrête la recherche en cours
            self.ai.cancel()
        self.game_id += 1
        self.ai = None
        self.busy = False
        self.game.new()
        self.info.config(text="")
        self.draw()
        self.update_status()
        self.maybe_ai_move()

    def update_status(self, text=None):
        if text is None:
            text = f"Au tour de : {NAMES[self.game.turn]}"
            if self.is_ai_turn():
                text += " (ordinateur)"
        self.status.config(text=text)

    def draw(self, hover=None):
        self.canvas.delete("all")
        win = set(self.game.win_cells)
        for r in range(ROWS):
            for c in range(COLS):
                x0, y0 = c * CELL + 8, r * CELL + 8
                on_line = (r, c) in win
                self.canvas.create_oval(
                    x0, y0, x0 + CELL - 16, y0 + CELL - 16,
                    fill=COLORS[self.game.board.get(r, c)],
                    outline="#ffffff" if on_line else "#123aa8",
                    width=5 if on_line else 2)
        if hover is not None and not self.game.over:
            x = hover * CELL
            self.canvas.create_rectangle(x, 0, x + CELL, ROWS * CELL,
                                         outline="#ffffff", width=2)

    def on_motion(self, e):
        if not self.game.over and not self.busy:
            self.draw(min(max(e.x // CELL, 0), COLS - 1))

    def on_click(self, e):
        if self.game.over or self.busy or self.is_ai_turn():
            return
        self.play(e.x // CELL)

    def play(self, col):
        if not self.game.play(col):
            return
        self.draw()
        if self.game.over:
            if self.game.winner is None:
                self.update_status("Match nul")
                messagebox.showinfo("Fin de partie", "Match nul !")
            else:
                name = NAMES[self.game.winner]
                self.update_status(f"Victoire de {name} !")
                messagebox.showinfo("Fin de partie", f"{name} a gagné !")
            return
        self.update_status()
        self.maybe_ai_move()

    # ------------------------------------------------------------ ordinateur
    # La recherche tourne dans un thread : la fenêtre ne se fige pas.
    def maybe_ai_move(self):
        if self.busy or not self.is_ai_turn():
            return
        self.busy = True
        self.update_status("L'ordinateur réfléchit...")
        ai = AI(self.game.turn, self._depth(), self._algo_key(), self._heur_key())
        self.ai = ai
        board, gid = self.game.board.copy(), self.game_id

        def work():
            self.results.put((gid, ai, ai.best_move(board)))

        threading.Thread(target=work, daemon=True).start()
        self.root.after(POLL_MS, self.poll_ai)

    def poll_ai(self):
        try:
            gid, ai, res = self.results.get_nowait()
        except queue.Empty:
            if self.busy:
                self.root.after(POLL_MS, self.poll_ai)
            return
        if gid != self.game_id or res is None:   # partie abandonnée entre-temps
            if self.busy:
                self.root.after(POLL_MS, self.poll_ai)
            return
        self.busy = False
        if abs(res.value) >= WIN_SCORE:
            val = "victoire forcée" if res.value > 0 else "défaite forcée"
        else:
            val = res.value
        self.info.config(
            text=f"{ALGORITHMS[ai.algo]} | profondeur {ai.depth} | heuristique "
                 f"{ai.heuristic} | nœuds : {res.nodes:,} | {res.seconds:.2f} s "
                 f"| valeur : {val}")
        self.play(res.col)


if __name__ == "__main__":
    root = tk.Tk()
    Connect4App(root)
    root.mainloop()