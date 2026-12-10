import random
from abc import ABC, abstractmethod

from board import Stone


class AIStrategy(ABC):
    @abstractmethod
    def choose(self, game):
        pass

    @staticmethod
    def _best(scores):
        top = max(score for score, _ in scores)
        return random.choice([move for score, move in scores if score == top])


class RandomStrategy(AIStrategy):
    def choose(self, game):
        moves = game.legal_moves()
        return random.choice(moves) if moves else None


class GoRandomStrategy(AIStrategy):
    ORTHOGONAL = ((0, 1), (0, -1), (1, 0), (-1, 0))

    def choose(self, game):
        me = game.current_stone
        moves = [move for move in game.legal_moves()
                 if not self._fills_eye(game.board, move, me) and not self._leaves_atari(game, move)]
        return random.choice(moves) if moves else None

    def _fills_eye(self, board, pos, stone):
        for dr, dc in self.ORTHOGONAL:
            r, c = pos.row + dr, pos.col + dc
            if board.in_bounds(r, c) and board.get(r, c) is not stone:
                return False
        return True

    def _leaves_atari(self, game, move):
        trial = game.clone()
        trial.place(move)
        return trial.liberties(move.row, move.col) < 2


class GomokuStrategy(AIStrategy):
    WIN = 100000
    FOUR = 1000
    LINE_SCORES = {
        (4, 2): 10000,
        (4, 1): 1000,
        (3, 2): 1000,
        (3, 1): 100,
        (2, 2): 100,
        (2, 1): 10,
        (1, 2): 10,
        (1, 1): 1,
    }
    DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))

    def choose(self, game):
        me = game.current_stone
        return self._best([(self._rank(game.board, move, me), move) for move in game.legal_moves()])

    def _rank(self, board, move, me):
        attack = self._total(board, move, me)
        defense = self._total(board, move, me.opposite())
        edge = min(move.row, move.col, board.size - 1 - move.row, board.size - 1 - move.col)
        forcing = [score for score in (attack, defense) if score >= self.FOUR]
        return (
            attack >= self.WIN,
            defense >= self.WIN,
            max(forcing, default=0),
            attack + defense + edge,
        )

    def _total(self, board, move, stone):
        return sum(self._line_score(board, move, dr, dc, stone) for dr, dc in self.DIRECTIONS)

    def _line_score(self, board, move, dr, dc, stone):
        count, open_ends = 1, 0
        for sign in (1, -1):
            r, c = move.row + sign * dr, move.col + sign * dc
            while board.in_bounds(r, c) and board.get(r, c) is stone:
                count += 1
                r += sign * dr
                c += sign * dc
            if board.in_bounds(r, c) and board.get(r, c) is Stone.EMPTY:
                open_ends += 1
        return self.WIN if count >= 5 else self.LINE_SCORES.get((count, open_ends), 0)


class ReversiStrategy(AIStrategy):
    INF = float("inf")
    WIN = 1000000
    SOLVE = 8
    ENDGAME = 12
    LOOKAHEAD = 8
    MOBILITY = 8
    CORNER = 200
    DISCS = 10
    _weight_tables = {}

    def choose(self, game):
        me = game.current_stone
        moves = game.legal_moves()
        empties = self._empties(game)
        depth = empties if empties <= self.SOLVE else 2
        if depth == 2 and len(moves) > self.LOOKAHEAD:
            ranked = sorted(((self._static(self._play(game, move), me), move) for move in moves),
                            key=lambda item: item[0], reverse=True)
            moves = [move for _, move in ranked[:self.LOOKAHEAD]]
        scores = [(-self._search(self._play(game, move), -self.INF, self.INF, depth - 1), move)
                  for move in moves]
        return self._best(scores)

    def _play(self, game, move):
        trial = game.clone()
        trial.place(move)
        return trial

    def _search(self, game, alpha, beta, depth):
        mover = game.current_stone
        moves = game.legal_moves()
        if not moves:
            return self._outcome(game, mover)
        if depth == 0:
            return self._static(game, mover)
        best = -self.INF
        for move in moves:
            score = -self._search(self._play(game, move), -beta, -alpha, depth - 1)
            best = max(best, score)
            alpha = max(alpha, best)
            if alpha >= beta:
                break
        return best

    def _static(self, game, me):
        board = game.board
        size = board.size
        table = self._weights(size)
        positional = 0
        mine = theirs = 0
        for r in range(size):
            for c in range(size):
                cell = board.get(r, c)
                if cell is me:
                    positional += table[r][c]
                    mine += 1
                elif cell is not Stone.EMPTY:
                    positional -= table[r][c]
                    theirs += 1
        if size * size - mine - theirs > self.ENDGAME:
            replies = game.legal_moves(me.opposite())
            corner_open = any(self._is_corner(reply, size) for reply in replies)
            mobility = len(game.legal_moves(me)) - len(replies)
            return positional + self.MOBILITY * mobility - (self.CORNER if corner_open else 0)
        return positional + self.DISCS * (mine - theirs)

    def _outcome(self, game, me):
        margin = game.board.count(me) - game.board.count(me.opposite())
        return self.WIN + margin if margin > 0 else -self.WIN + margin if margin < 0 else 0

    @staticmethod
    def _empties(game):
        board = game.board
        return board.size * board.size - board.count(Stone.BLACK) - board.count(Stone.WHITE)

    def _weights(self, size):
        if size not in self._weight_tables:
            self._weight_tables[size] = [[self._weight(r, c, size) for c in range(size)] for r in range(size)]
        return self._weight_tables[size]

    @staticmethod
    def _is_corner(pos, size):
        return pos.row in (0, size - 1) and pos.col in (0, size - 1)

    @staticmethod
    def _weight(r, c, size):
        dr = min(r, size - 1 - r)
        dc = min(c, size - 1 - c)
        if dr == 0 and dc == 0:
            return 100
        if (dr == 0 and dc == 1) or (dr == 1 and dc == 0):
            return -20
        if dr == 1 and dc == 1:
            return -50
        if dr == 0:
            return 10
        if dr == 1 or dc == 1:
            return -2
        return 1


class AIFactory:
    _registry = {
        "gomoku": {1: RandomStrategy, 2: GomokuStrategy},
        "go": {1: GoRandomStrategy},
        "reversi": {1: RandomStrategy, 2: ReversiStrategy},
    }

    @classmethod
    def levels(cls, game_type):
        return sorted(cls._registry.get(game_type, {}))

    @classmethod
    def create(cls, game_type, level):
        strategies = cls._registry.get(game_type, {})
        if level not in strategies:
            raise ValueError("该棋类不支持{}级AI，可用等级：{}".format(level, "、".join(str(n) for n in sorted(strategies))))
        return strategies[level]()
