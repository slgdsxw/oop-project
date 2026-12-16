"""对局流程与棋类规则：Game 抽象基类与五子棋、围棋、黑白棋实现"""

import copy
from abc import ABC, abstractmethod

from board import Board, Position, Stone


class MoveRecord:
    """一步棋的记录，悔棋时按记录逆向还原"""

    def __init__(self, stone, position=None, captured=None):
        self.stone = stone  # 行棋方
        self.position = position  # 落子坐标，虚着时为 None
        self.captured = captured or []  # 该步提掉的对方棋子坐标，黑白棋中为被翻转的棋子


class Game(ABC):
    """对局基类（模板方法）：落子、虚着、悔棋的公共流程在此固化，规则差异留给子类的钩子"""

    def __init__(self, size):
        self._board = Board(size)
        self._current_stone = Stone.BLACK
        self._history = []  # 已下的每一步棋
        self._finished = False  # 对局是否结束
        self._winner = None  # 获胜方，平局为 None
        self._result_text = ""  # 终局结果描述
        self._notice = ""  # 待展示的一次性提示，如被迫弃权

    @property
    def board(self):
        return self._board

    @property
    def current_stone(self):
        return self._current_stone

    @property
    def finished(self):
        return self._finished

    @property
    def winner(self):
        return self._winner

    @property
    def result_text(self):
        return self._result_text

    @property
    def history(self):
        return list(self._history)

    @property
    def notice(self):
        return self._notice

    def take_notice(self):
        """取走并清空一次性提示，保证同一条提示只展示一次"""
        notice, self._notice = self._notice, ""
        return notice

    @abstractmethod
    def game_name(self):
        """棋类名称"""
        pass

    @abstractmethod
    def allow_pass(self):
        """本棋类是否允许虚着"""
        pass

    @abstractmethod
    def try_place(self, position):
        """按规则落子并记录历史，不合法时抛出 ValueError；不含行棋方切换"""
        pass

    def legal_moves(self):
        """当前行棋方的全部合法落点，默认为所有空位，有限制的棋类覆盖此方法"""
        return list(self._board.empty_positions())

    def clone(self):
        """复制对局并单独复制棋盘与历史，供 AI 试演落子而不影响真实对局"""
        other = copy.copy(self)
        other._board = self._board.copy()
        other._history = self._history[:]
        return other

    def place(self, position):
        """落子的模板方法：清理提示、执行规则、切换行棋方，再由钩子处理落子后的规则"""
        if self._finished:
            raise RuntimeError("对局已结束，无法落子")
        self._notice = ""
        self.try_place(position)
        self._switch_turn()
        self._after_move()

    def pass_move(self):
        """虚着：只记录一步空着并交换行棋方"""
        if self._finished:
            raise RuntimeError("对局已结束，无法虚着")
        if not self.allow_pass():
            raise RuntimeError("当前棋类不支持虚着")
        self._notice = ""
        self._history.append(MoveRecord(self._current_stone))
        self._switch_turn()
        self._after_pass()

    def undo(self):
        """悔棋：撤掉最后一手并把被提掉的棋子放回"""
        if self._finished:
            raise RuntimeError("对局已结束，无法悔棋")
        if not self._history:
            raise RuntimeError("无棋可悔")
        record = self._history.pop()
        if record.position is not None:
            self._board.set(record.position.row, record.position.col, Stone.EMPTY)
        # 被提掉或翻转的棋子原属行棋方的对手，放回时恢复为对方棋子
        for r, c in record.captured:
            self._board.set(r, c, record.stone.opposite())
        self._current_stone = record.stone
        self._notice = ""

    def resign(self, stone):
        """投子认负：stone 方认输，对方获胜"""
        if self._finished:
            raise RuntimeError("对局已结束")
        self._notice = ""
        self._finish(stone.opposite(), "执{}方投子认负".format(stone.symbol()))

    def _after_pass(self):
        """虚着后的钩子，默认不做任何事"""
        pass

    def _after_move(self):
        """落子后的钩子，子类在此处理判胜、被迫弃权等规则"""
        pass

    def _finish(self, winner, text):
        self._finished = True
        self._winner = winner
        self._result_text = text

    def _switch_turn(self):
        self._current_stone = self._current_stone.opposite()

    def snapshot(self):
        """导出可序列化的局面与历史，存档和录像共用"""
        return {
            "game": type(self).__name__,
            "size": self._board.size,
            "current": self._current_stone.name,
            "finished": self._finished,
            "winner": None if self._winner is None else self._winner.name,
            "result": self._result_text,
            "board": [[cell.name for cell in row] for row in self._board._grid],
            "history": [
                {
                    "stone": m.stone.name,
                    "pos": None if m.position is None else [m.position.row, m.position.col],
                    "captured": [list(p) for p in m.captured],
                }
                for m in self._history
            ],
        }

    def restore(self, data):
        """从 snapshot() 的数据恢复局面"""
        size = data["size"]
        if not isinstance(size, int) or size < 8 or size > 19:
            raise ValueError("存档中棋盘大小不合法")
        grid = [[Stone[cell] for cell in row] for row in data["board"]]
        if len(grid) != size or any(len(row) != size for row in grid):
            raise ValueError("存档棋盘数据不合法")
        self._board = Board(size)
        self._board.load_grid(grid)
        self._current_stone = Stone[data["current"]]
        self._history = []
        for m in data["history"]:
            pos = None if m["pos"] is None else Position(m["pos"][0], m["pos"][1])
            captured = [tuple(p) for p in m["captured"]]
            self._history.append(MoveRecord(Stone[m["stone"]], pos, captured))
        self._finished = bool(data.get("finished", False))
        winner = data.get("winner")
        self._winner = None if winner is None else Stone[winner]
        self._result_text = data.get("result", "")
        self._notice = ""


class GomokuGame(Game):
    """五子棋：先连成五子者胜，棋盘下满为平局"""

    def game_name(self):
        return "五子棋"

    def allow_pass(self):
        return False

    def try_place(self, position):
        r, c = position.row, position.col
        if not self._board.in_bounds(r, c):
            raise ValueError("落子位置超出棋盘范围")
        if self._board.get(r, c) is not Stone.EMPTY:
            raise ValueError("该位置已有棋子")
        stone = self._current_stone
        self._board.set(r, c, stone)
        self._history.append(MoveRecord(stone, Position(r, c)))
        if self._has_five(r, c, stone):
            self._finish(stone, "执{}方连成五子获胜".format(stone.symbol()))
        elif self._board.is_full():
            self._finish(None, "棋盘已满，平局")

    def _has_five(self, row, col, stone):
        """以落点为中心，沿四个方向向两侧数连续的同色棋子"""
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            count = 1
            for sign in (1, -1):
                r, c = row + sign * dr, col + sign * dc
                while self._board.in_bounds(r, c) and self._board.get(r, c) is stone:
                    count += 1
                    r += sign * dr
                    c += sign * dc
            if count >= 5:
                return True
        return False


class GoGame(Game):
    """围棋：提子、禁自杀、禁全局同形，双方连续虚着后数子"""

    def __init__(self, size):
        super().__init__(size)
        self._position_history = {self._board.key()}  # 已出现过的全部局面，用于禁止全局同形

    def game_name(self):
        return "围棋"

    def allow_pass(self):
        return True

    def legal_moves(self):
        """逐个空位试演，返回不自杀且不违反同形规则的落点"""
        stone = self._current_stone
        moves = []
        for pos in self._board.empty_positions():
            _, error = self._resolve(pos.row, pos.col, stone)
            if error is None:
                moves.append(pos)
        return moves

    def try_place(self, position):
        """先试演确认合法，再真正落子、提子并登记新局面"""
        r, c = position.row, position.col
        if not self._board.in_bounds(r, c):
            raise ValueError("落子位置超出棋盘范围")
        if self._board.get(r, c) is not Stone.EMPTY:
            raise ValueError("该位置已有棋子")
        stone = self._current_stone
        captured, error = self._resolve(r, c, stone)
        if error is not None:
            raise ValueError(error)
        self._board.set(r, c, stone)
        for rr, cc in captured:
            self._board.set(rr, cc, Stone.EMPTY)
        self._position_history.add(self._board.key())
        self._history.append(MoveRecord(stone, Position(r, c), captured))
        if self._board.is_full():
            self._score_and_finish()

    def undo(self):
        """悔棋后已出现的局面集合无法直接回退，按历史重新生成"""
        super().undo()
        self._position_history = self._position_keys()

    def clone(self):
        other = super().clone()
        other._position_history = set(self._position_history)
        return other

    def _after_pass(self):
        """双方连续虚着即终局，进入数子"""
        if len(self._history) >= 2 and \
                self._history[-1].position is None and \
                self._history[-2].position is None:
            self._score_and_finish()

    def restore(self, data):
        super().restore(data)
        self._position_history = self._position_keys()

    def _resolve(self, row, col, stone):
        """在棋盘上试演一步再复原，返回被提棋子与犯规原因（合法时原因为 None）"""
        opponent = stone.opposite()
        self._board.set(row, col, stone)
        captured = self._capture_groups(opponent)
        error = None
        if not captured and self._group_liberty(row, col) == 0:
            error = "落子后己方棋子无气，不允许自杀"
        elif self._board.key() in self._position_history:
            error = "落子违反打劫规则（禁止全局同形）"
        self._board.set(row, col, Stone.EMPTY)
        for r, c in captured:
            self._board.set(r, c, opponent)
        return captured, error

    def _position_keys(self):
        """从空盘重放历史，收集途中出现过的每个局面"""
        scratch = Board(self._board.size)
        keys = {scratch.key()}
        for record in self._history:
            if record.position is not None:
                scratch.set(record.position.row, record.position.col, record.stone)
            for r, c in record.captured:
                scratch.set(r, c, Stone.EMPTY)
            keys.add(scratch.key())
        keys.add(self._board.key())
        return keys

    def _neighbors(self, r, c):
        for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            nr, nc = r + dr, c + dc
            if self._board.in_bounds(nr, nc):
                yield nr, nc

    def _collect_group(self, r, c):
        """洪水填充，收集与 (r, c) 连通的同色棋块"""
        color = self._board.get(r, c)
        group = {(r, c)}
        frontier = [(r, c)]
        while frontier:
            cr, cc = frontier.pop()
            for nr, nc in self._neighbors(cr, cc):
                if (nr, nc) not in group and self._board.get(nr, nc) is color:
                    group.add((nr, nc))
                    frontier.append((nr, nc))
        return group

    def _group_liberty(self, r, c):
        """棋块的气数"""
        liberties = set()
        for gr, gc in self._collect_group(r, c):
            for nr, nc in self._neighbors(gr, gc):
                if self._board.get(nr, nc) is Stone.EMPTY:
                    liberties.add((nr, nc))
        return len(liberties)

    def liberties(self, row, col):
        return self._group_liberty(row, col)

    def _capture_groups(self, color):
        """提掉 color 方所有无气的棋块，返回被提坐标"""
        captured = []
        seen = set()
        for r, c in list(self._board.occupied()):
            if self._board.get(r, c) is not color or (r, c) in seen:
                continue
            group = self._collect_group(r, c)
            seen |= group
            has_liberty = False
            for gr, gc in group:
                for nr, nc in self._neighbors(gr, gc):
                    if self._board.get(nr, nc) is Stone.EMPTY:
                        has_liberty = True
                        break
                if has_liberty:
                    break
            if not has_liberty:
                for gr, gc in group:
                    self._board.set(gr, gc, Stone.EMPTY)
                captured.extend(sorted(group))
        return captured

    def _score_and_finish(self):
        """数子法：空点归给唯一相邻的一方，黑贴 7.5 目后判胜"""
        black = self._board.count(Stone.BLACK)
        white = self._board.count(Stone.WHITE)
        visited = set()
        for r in range(self._board.size):
            for c in range(self._board.size):
                if self._board.get(r, c) is not Stone.EMPTY or (r, c) in visited:
                    continue
                region = {(r, c)}
                frontier = [(r, c)]
                borders = set()
                while frontier:
                    cr, cc = frontier.pop()
                    for nr, nc in self._neighbors(cr, cc):
                        cell = self._board.get(nr, nc)
                        if cell is Stone.EMPTY:
                            if (nr, nc) not in region:
                                region.add((nr, nc))
                                frontier.append((nr, nc))
                        else:
                            borders.add(cell)
                visited |= region
                if borders == {Stone.BLACK}:
                    black += len(region)
                elif borders == {Stone.WHITE}:
                    white += len(region)
        komi = 7.5
        if black > white + komi:
            self._finish(Stone.BLACK, "黑{} 白{}（贴{}目），黑胜".format(black, white, komi))
        elif white + komi > black:
            self._finish(Stone.WHITE, "黑{} 白{}（贴{}目），白胜".format(black, white, komi))
        else:
            self._finish(None, "黑{} 白{}（贴{}目），平局".format(black, white, komi))


class ReversiGame(Game):
    """黑白棋：落子必须夹住并翻转对方棋子，无棋可下的一方被迫弃权"""

    DIRECTIONS = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))

    def __init__(self, size):
        super().__init__(size)
        # 初始四子置于棋盘中央
        mid = size // 2
        self._board.set(mid - 1, mid - 1, Stone.WHITE)
        self._board.set(mid - 1, mid, Stone.BLACK)
        self._board.set(mid, mid - 1, Stone.BLACK)
        self._board.set(mid, mid, Stone.WHITE)

    def game_name(self):
        return "黑白棋"

    def allow_pass(self):
        return False

    def legal_moves(self, stone=None):
        """能夹住对方棋子的空位；stone 用于查询指定一方（判断弃权时查对方）"""
        if stone is None:
            stone = self._current_stone
        return [pos for pos in self._board.empty_positions()
                if self._flips(pos.row, pos.col, stone)]

    def try_place(self, position):
        """合法时落子并翻转被夹住的棋子，翻转坐标记入历史以便悔棋"""
        r, c = position.row, position.col
        if not self._board.in_bounds(r, c):
            raise ValueError("落子位置超出棋盘范围")
        if self._board.get(r, c) is not Stone.EMPTY:
            raise ValueError("该位置已有棋子")
        stone = self._current_stone
        flipped = self._flips(r, c, stone)
        if not flipped:
            raise ValueError("该位置无法夹住对方棋子")
        self._board.set(r, c, stone)
        for fr, fc in flipped:
            self._board.set(fr, fc, stone)
        self._history.append(MoveRecord(stone, Position(r, c), flipped))

    def _after_move(self):
        """检查接下来该行棋的一方：无棋可下则被迫弃权；双方都无棋可下或棋盘已满则数子终局"""
        passer = self._current_stone
        if self._board.is_full() or not self.legal_moves(passer):
            if self._board.is_full() or not self.legal_moves(passer.opposite()):
                self._count_and_finish()
            else:
                self._notice = "执{}方无合法棋步，被迫弃权".format(passer.symbol())
                self._switch_turn()

    def _flips(self, row, col, stone):
        """在 (row, col) 落 stone 子时，沿八个方向会被翻转的对方棋子坐标"""
        if self._board.get(row, col) is not Stone.EMPTY:
            return []
        opponent = stone.opposite()
        flipped = []
        for dr, dc in self.DIRECTIONS:
            r, c = row + dr, col + dc
            line = []
            while self._board.in_bounds(r, c) and self._board.get(r, c) is opponent:
                line.append((r, c))
                r += dr
                c += dc
            if line and self._board.in_bounds(r, c) and self._board.get(r, c) is stone:
                flipped.extend(line)
        return flipped

    def _count_and_finish(self):
        """数子判胜"""
        black = self._board.count(Stone.BLACK)
        white = self._board.count(Stone.WHITE)
        text = "黑{} 白{}".format(black, white)
        if black > white:
            self._finish(Stone.BLACK, text + "，黑胜")
        elif white > black:
            self._finish(Stone.WHITE, text + "，白胜")
        else:
            self._finish(None, text + "，平局")
