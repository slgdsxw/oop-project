"""棋盘模型：棋子枚举、坐标与棋盘"""

from enum import Enum


class Stone(Enum):
    """棋子：空、黑、白"""

    EMPTY = 0
    BLACK = 1
    WHITE = 2

    def opposite(self):
        if self is Stone.EMPTY:
            return Stone.EMPTY
        return Stone.BLACK if self is Stone.WHITE else Stone.WHITE

    def symbol(self):
        return {Stone.EMPTY: ".", Stone.BLACK: "X", Stone.WHITE: "O"}[self]

    @property
    def label(self):
        return {Stone.EMPTY: "空", Stone.BLACK: "黑", Stone.WHITE: "白"}[self]


class Position:
    """棋盘坐标，行列从 0 开始，显示时转为从 1 开始"""

    def __init__(self, row, col):
        self.row = row
        self.col = col

    def __eq__(self, other):
        return isinstance(other, Position) and self.row == other.row and self.col == other.col

    def __hash__(self):
        return hash((self.row, self.col))

    def __repr__(self):
        return "Position({},{})".format(self.row, self.col)

    @property
    def text(self):
        return "{},{}".format(self.row + 1, self.col + 1)

    @classmethod
    def parse(cls, text, size=None):
        parts = text.replace("，", ",").split(",")
        if len(parts) != 2:
            raise ValueError("坐标格式应为 行,列")
        try:
            row = int(parts[0].strip())
            col = int(parts[1].strip())
        except ValueError:
            raise ValueError("坐标必须是整数")
        if row < 1 or col < 1:
            raise ValueError("坐标必须从 1 开始")
        if size is not None and (row > size or col > size):
            raise ValueError("坐标超出棋盘范围")
        return cls(row - 1, col - 1)


class Board:
    """方格棋盘，只负责存取棋子，不含规则"""

    def __init__(self, size):
        self._size = size
        self._grid = [[Stone.EMPTY for _ in range(size)] for _ in range(size)]

    @property
    def size(self):
        return self._size

    def in_bounds(self, row, col):
        return 0 <= row < self._size and 0 <= col < self._size

    def get(self, row, col):
        return self._grid[row][col]

    def set(self, row, col, stone):
        self._grid[row][col] = stone

    def is_full(self):
        return all(self.get(r, c) is not Stone.EMPTY
                   for r in range(self._size)
                   for c in range(self._size))

    def count(self, stone):
        return sum(1 for r in range(self._size) for c in range(self._size)
                   if self.get(r, c) is stone)

    def occupied(self):
        for r in range(self._size):
            for c in range(self._size):
                if self.get(r, c) is not Stone.EMPTY:
                    yield r, c

    def empty_positions(self):
        for r in range(self._size):
            for c in range(self._size):
                if self.get(r, c) is Stone.EMPTY:
                    yield Position(r, c)

    def key(self):
        """局面的可哈希表示，用于禁止全局同形"""
        return tuple(tuple(row) for row in self._grid)

    def copy(self):
        """深拷贝棋盘，供 AI 试演落子时使用"""
        clone = Board(self._size)
        clone.load_grid(self._grid)
        return clone

    def load_grid(self, grid):
        self._grid = [row[:] for row in grid]
