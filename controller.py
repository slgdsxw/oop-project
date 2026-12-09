import json

from account import AccountStore, GuestAccount
from board import Stone
from game import GomokuGame, GoGame, ReversiGame
from player import HumanPlayer


class GameFactory:
    _registry = {
        "gomoku": (GomokuGame, 15),
        "go": (GoGame, 9),
        "reversi": (ReversiGame, 8),
    }

    @classmethod
    def available_types(cls):
        return list(cls._registry.keys())

    @classmethod
    def create(cls, game_type, size=None):
        entry = cls._registry.get(game_type)
        if entry is None:
            raise ValueError("不支持的游戏类型：{}".format(game_type))
        game_cls, default_size = entry
        return cls._build(game_cls, default_size if size is None else size)

    @classmethod
    def create_named(cls, class_name, size):
        for game_cls, _ in cls._registry.values():
            if game_cls.__name__ == class_name:
                return cls._build(game_cls, size)
        raise ValueError("存档中游戏类型不合法")

    @classmethod
    def type_of(cls, game):
        for game_type, (game_cls, _) in cls._registry.items():
            if isinstance(game, game_cls):
                return game_type
        raise ValueError("未注册的对局类型：{}".format(type(game).__name__))

    @classmethod
    def _build(cls, game_cls, size):
        if not isinstance(size, int) or size < 8 or size > 19:
            raise ValueError("棋盘大小必须在 8 到 19 之间")
        return game_cls(size)


class GameController:
    def __init__(self, accounts=None):
        self._accounts = accounts or AccountStore()
        self._game = None
        self._seats = {stone: HumanPlayer(GuestAccount()) for stone in (Stone.BLACK, Stone.WHITE)}
        self._settled = True

    @property
    def game(self):
        return self._game

    def seat(self, stone):
        return self._seats[stone]

    def register(self, username, password):
        return self._accounts.register(username, password)

    def login(self, stone, username, password):
        account = self._accounts.login(username, password)
        if any(seat.account is account for seat in self._seats.values()):
            raise ValueError("该账号已登录，请先 logout")
        player = HumanPlayer(account)
        self._seats[stone] = player
        return player

    def logout(self, stone):
        self._seats[stone] = HumanPlayer(GuestAccount())

    def new_game(self, game_type, size=None):
        self._game = GameFactory.create(game_type, size)
        self._settled = False
        return self._game

    def restart(self):
        self._require_game()
        self._game = GameFactory.create(GameFactory.type_of(self._game), self._game.board.size)
        self._settled = False
        return self._game

    def place(self, position):
        self._require_active_game()
        self._game.place(position)
        self._settle()

    def pass_move(self):
        self._require_active_game()
        self._game.pass_move()
        self._settle()

    def undo(self):
        self._require_game()
        self._game.undo()

    def resign(self, stone):
        self._require_game()
        self._game.resign(stone)
        self._settle()

    def save(self, path):
        self._require_game()
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self._game.snapshot(), f, ensure_ascii=False, indent=2)
        except OSError as e:
            raise RuntimeError("保存局面失败：{}".format(e))

    def load(self, path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except OSError as e:
            raise RuntimeError("读取存档失败：{}".format(e))
        except json.JSONDecodeError:
            raise RuntimeError("存档文件格式不合法")
        try:
            game = GameFactory.create_named(data.get("game"), data.get("size"))
            game.restore(data)
        except (KeyError, ValueError, TypeError, AttributeError) as e:
            raise ValueError("存档数据不合法：{}".format(e))
        self._game = game
        self._settled = game.finished
        return game

    def _settle(self):
        if self._settled or not self._game.finished:
            return
        self._settled = True
        winner = self._game.winner
        for stone, seat in self._seats.items():
            seat.settle(winner is stone)
        self._accounts.save()

    def _require_game(self):
        if self._game is None:
            raise RuntimeError("当前没有对局，请先开始游戏")

    def _require_active_game(self):
        self._require_game()
        if self._game.finished:
            raise RuntimeError("对局已结束，请重新开始游戏")
