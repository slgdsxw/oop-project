"""AI 策略：一级随机落子，二级按评分函数选点，由 AIFactory 按棋类和等级创建"""

import random
from abc import ABC, abstractmethod

from board import Stone


class AIStrategy(ABC):
    """AI 策略接口（策略模式）：由当前局面选出落点，无法落子时返回 None 表示虚着"""

    @abstractmethod
    def choose(self, game):
        pass

    @staticmethod
    def _best(scores):
        """在并列最高分的落点中随机选一个，避免每局走法完全相同"""
        top = max(score for score, _ in scores)
        return random.choice([move for score, move in scores if score == top])


class RandomStrategy(AIStrategy):
    """一级 AI：在合法落点中随机选择"""

    def choose(self, game):
        moves = game.legal_moves()
        return random.choice(moves) if moves else None


class GoRandomStrategy(AIStrategy):
    """围棋一级 AI：随机落子，但不填自己的眼、不把自己走成叫吃，避免对局没完没了"""

    ORTHOGONAL = ((0, 1), (0, -1), (1, 0), (-1, 0))

    def choose(self, game):
        me = game.current_stone
        moves = [move for move in game.legal_moves()
                 if not self._fills_eye(game.board, move, me) and not self._leaves_atari(game, move)]
        return random.choice(moves) if moves else None

    def _fills_eye(self, board, pos, stone):
        """该空点上下左右都是己方棋子即视为眼"""
        for dr, dc in self.ORTHOGONAL:
            r, c = pos.row + dr, pos.col + dc
            if board.in_bounds(r, c) and board.get(r, c) is not stone:
                return False
        return True

    def _leaves_atari(self, game, move):
        """试演落子后，该子所在棋块只剩一口气（叫吃）"""
        trial = game.clone()
        trial.place(move)
        return trial.liberties(move.row, move.col) < 2


class GomokuStrategy(AIStrategy):
    """五子棋二级 AI：按棋形（连子数、两端是否空）给每个落点算攻防得分"""

    WIN = 100000  # 成五
    FOUR = 1000  # 冲四、活三等强制手段的门槛
    # (连子数, 开放端数) 对应的棋形分值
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
        """落点优先级，依次比较：自己能成五、必须挡对方的五、冲四或活三等强制手段、攻防总分"""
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
        """stone 方若在 move 落子，四个方向棋形分之和；attack 查己方，defense 查对方"""
        return sum(self._line_score(board, move, dr, dc, stone) for dr, dc in self.DIRECTIONS)

    def _line_score(self, board, move, dr, dc, stone):
        """假设在 move 落 stone 子，沿 (dr, dc) 方向的连子数与开放端数对应的分值"""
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
    """黑白棋二级 AI：带 alpha-beta 剪枝的两层搜索，剩余空位很少时改为完全求解"""

    INF = float("inf")
    WIN = 1000000
    SOLVE = 8  # 剩余空位不超过此数时完全求解
    ENDGAME = 12  # 剩余空位不超过此数时改按棋子数差评价
    LOOKAHEAD = 8  # 两层搜索只保留静态评分最高的前几个候选
    MOBILITY = 8
    CORNER = 200
    DISCS = 10
    _weight_tables = {}

    def choose(self, game):
        """每个候选落点之后按对方视角搜索，取得分最高的落点"""
        me = game.current_stone
        moves = game.legal_moves()
        empties = self._empties(game)
        # 残局完全求解，否则只搜两层
        depth = empties if empties <= self.SOLVE else 2
        # 候选太多时只保留静态评分最高的前 LOOKAHEAD 个
        if depth == 2 and len(moves) > self.LOOKAHEAD:
            ranked = sorted(((self._static(self._play(game, move), me), move) for move in moves),
                            key=lambda item: item[0], reverse=True)
            moves = [move for _, move in ranked[:self.LOOKAHEAD]]
        scores = [(-self._search(self._play(game, move), -self.INF, self.INF, depth - 1), move)
                  for move in moves]
        return self._best(scores)

    def _play(self, game, move):
        """在克隆局面上试演一步，不影响真实对局"""
        trial = game.clone()
        trial.place(move)
        return trial

    def _search(self, game, alpha, beta, depth):
        """negamax 搜索（alpha-beta 剪枝），返回当前行棋方视角的分值；深度用尽或无棋可下时直接评分"""
        mover = game.current_stone
        moves = game.legal_moves()
        if not moves:
            return self._outcome(game, mover)
        if depth == 0:
            return self._static(game, mover)
        best = -self.INF
        for move in moves:
            # 对方视角的最优值取负，就是本方视角的得分
            score = -self._search(self._play(game, move), -beta, -alpha, depth - 1)
            best = max(best, score)
            alpha = max(alpha, best)
            if alpha >= beta:
                break
        return best

    def _static(self, game, me):
        """静态评分：位置权重 + 行动力 - 送角罚分；临近终局改用位置权重 + 棋子数差"""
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
        """终局分值：胜为 WIN + 子数差，负为 -WIN + 子数差，平为 0"""
        margin = game.board.count(me) - game.board.count(me.opposite())
        return self.WIN + margin if margin > 0 else -self.WIN + margin if margin < 0 else 0

    @staticmethod
    def _empties(game):
        board = game.board
        return board.size * board.size - board.count(Stone.BLACK) - board.count(Stone.WHITE)

    def _weights(self, size):
        """按棋盘大小缓存位置权重表"""
        if size not in self._weight_tables:
            self._weight_tables[size] = [[self._weight(r, c, size) for c in range(size)] for r in range(size)]
        return self._weight_tables[size]

    @staticmethod
    def _is_corner(pos, size):
        return pos.row in (0, size - 1) and pos.col in (0, size - 1)

    @staticmethod
    def _weight(r, c, size):
        """位置权重：角最高，紧邻角的点位为负（容易送角）"""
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
    """AI 工厂（简单工厂 + 注册表）：新增棋类或等级只需在注册表中登记"""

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
        """创建指定棋类、等级的 AI 策略，不支持时抛出 ValueError"""
        strategies = cls._registry.get(game_type, {})
        if level not in strategies:
            raise ValueError("该棋类不支持{}级AI，可用等级：{}".format(level, "、".join(str(n) for n in sorted(strategies))))
        return strategies[level]()
