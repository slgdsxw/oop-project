"""游戏工厂与后端控制门面：客户端只与本模块交互"""

from datetime import datetime

from account import AccountStore, GuestAccount
from ai import AIFactory
from board import Stone
from game import GomokuGame, GoGame, ReversiGame
from player import AIPlayer, HumanPlayer, profile_text
from replay import Replayer, RecordStore


class GameFactory:
    """游戏工厂（简单工厂 + 注册表）：新增棋类只需在注册表中登记一个 Game 子类"""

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
        """按类型名创建对局，size 省略时用该棋类的默认大小"""
        entry = cls._registry.get(game_type)
        if entry is None:
            raise ValueError("不支持的游戏类型：{}".format(game_type))
        game_cls, default_size = entry
        return cls._build(game_cls, default_size if size is None else size)

    @classmethod
    def create_named(cls, class_name, size):
        """按类名创建对局，供读取存档和回放时还原对局类型"""
        for game_cls, _ in cls._registry.values():
            if game_cls.__name__ == class_name:
                return cls._build(game_cls, size)
        raise ValueError("存档中游戏类型不合法")

    @classmethod
    def type_of(cls, game):
        """由对局实例反查类型名"""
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
    """控制门面（门面模式）：维护当前对局、双方参与者与登录状态，协调账号与录像存储"""

    def __init__(self, accounts=None, records=None):
        self._accounts = accounts or AccountStore()
        self._records = records or RecordStore()
        self._game = None
        # 各方位已登录的玩家，默认游客
        self._seats = {stone: HumanPlayer(GuestAccount()) for stone in (Stone.BLACK, Stone.WHITE)}
        self._players = dict(self._seats)  # 当前对局的实际参与者，可能被 AI 替换
        self._settled = True  # 当前对局是否已结算过战绩

    @property
    def game(self):
        return self._game

    def player_of(self, stone):
        return self._players[stone]

    def take_notice(self):
        """转交对局产生的一次性提示（如被迫弃权）"""
        return self._game.take_notice() if self._game is not None else ""

    def register(self, username, password):
        return self._accounts.register(username, password)

    def login(self, stone, username, password):
        """登录到指定方位，同一账号不能同时占用两个方位"""
        account = self._accounts.login(username, password)
        if any(seat.account is account for seat in self._seats.values()):
            raise ValueError("该账号已登录，请先 logout")
        player = HumanPlayer(account)
        self._seats[stone] = player
        self._adopt(player, stone)
        return player

    def logout(self, stone):
        """退出登录，该方位恢复为游客"""
        guest = HumanPlayer(GuestAccount())
        self._seats[stone] = guest
        self._adopt(guest, stone)

    def _adopt(self, player, stone):
        """新玩家接管该方位上的人类参与者，进行中的对局立即生效"""
        if not self._players[stone].is_ai:
            self._players[stone] = player

    def new_game(self, game_type, size=None, black_level=None, white_level=None):
        """开始新对局：未指定 AI 的方位沿用已登录的玩家，指定 AI 的方位由工厂创建"""
        players = {
            Stone.BLACK: self._match_player(game_type, Stone.BLACK, black_level),
            Stone.WHITE: self._match_player(game_type, Stone.WHITE, white_level),
        }
        game = GameFactory.create(game_type, size)
        self._players = players
        self._game = game
        self._settled = False
        return game

    def _match_player(self, game_type, stone, level):
        if level is None:
            return self._seats[stone]
        return AIPlayer(AIFactory.create(game_type, level), level)

    def restart(self):
        """以相同棋类和大小重新开始"""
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

    def play_ai_move(self):
        """让当前行棋的 AI 走一步：有落点则落子，返回 None 则虚着"""
        self._require_active_game()
        stone = self._game.current_stone
        player = self._players[stone]
        if not player.is_ai:
            raise RuntimeError("当前行棋方不是AI")
        move = player.choose(self._game)
        if move is None:
            self._game.pass_move()
        else:
            self._game.place(move)
        self._settle()
        return self._game.history[-1]

    def ai_to_move(self):
        """对局未结束且轮到 AI 行棋"""
        return self._game is not None and not self._game.finished and self._players[self._game.current_stone].is_ai

    def ai_vs_ai(self):
        """双方都是 AI"""
        return self._game is not None and all(player.is_ai for player in self._players.values())

    def undo(self):
        """悔棋；玩家对 AI 时连同 AI 的应手一起撤销，返回撤销的手数"""
        self._require_game()
        self._game.undo()
        plies = 1
        if not self.ai_vs_ai() and self._game.history and self._players[self._game.current_stone].is_ai:
            self._game.undo()
            plies += 1
        return plies

    def resign(self, stone=None):
        """当前行棋方（或指定方）投子认负"""
        self._require_game()
        stone = self._game.current_stone if stone is None else stone
        self._game.resign(stone)
        self._settle()
        return stone

    def save(self, path=None):
        """保存录像：指定路径则存到该文件，否则归入每个已登录玩家的录像目录"""
        self._require_game()
        recording = self.recording()
        if path is not None:
            return [self._records.save(recording, path)]
        owners = [player.account.name for player in self._players.values()
                  if not player.is_ai and player.account.is_registered]
        if not owners:
            raise RuntimeError("没有已登录的玩家，请指定文件路径")
        return [self._records.save_for(recording, owner) for owner in owners]

    def recordings(self):
        """列出所有已登录玩家的录像"""
        recordings = []
        for seat in self._seats.values():
            if seat.account.is_registered:
                name = seat.account.name
                recordings.append((name, [(path, self._recording_text(data))
                                          for path, data in self._records.list_for(name)]))
        if not recordings:
            raise RuntimeError("没有已登录的玩家，请先 login")
        return recordings

    def recording(self):
        """生成录像数据：局面快照、双方档案与保存时间"""
        self._require_game()
        recording = dict(self._game.snapshot())
        recording["game_name"] = self._game.game_name()
        recording["black"] = self._players[Stone.BLACK].profile
        recording["white"] = self._players[Stone.WHITE].profile
        recording["saved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return recording

    def load(self, path):
        """读取存档并继续对局，参与者恢复为当前登录的玩家"""
        game = self._restore(self._records.load(path))
        self._players = dict(self._seats)
        self._game = game
        self._settled = game.finished
        return game

    def open_replay(self, path):
        """读取录像并校验：着法能重放出存档中记录的局面才进入回放"""
        data = self._records.load(path)
        opening = GameFactory.create_named(data.get("game"), data.get("size"))
        try:
            players = {stone: self._player_text(data.get(key))
                       for stone, key in ((Stone.BLACK, "black"), (Stone.WHITE, "white"))}
            replayer = Replayer(opening, data["history"], players)
            replayer.seek(replayer.total)
            if replayer.game.board.key() != self._board_key(data):
                raise ValueError("着法记录与存档局面不一致")
            replayer.seek(0)
        except (AttributeError, IndexError, KeyError, TypeError, ValueError) as e:
            raise ValueError("录像数据不合法：{}".format(e))
        return replayer

    @staticmethod
    def _board_key(data):
        return tuple(tuple(Stone[cell] for cell in row) for row in data["board"])

    def _restore(self, data):
        game = GameFactory.create_named(data.get("game"), data.get("size"))
        try:
            game.restore(data)
        except (AttributeError, IndexError, KeyError, TypeError, ValueError) as e:
            raise ValueError("存档数据不合法：{}".format(e))
        return game

    @staticmethod
    def _player_text(value):
        """档案缺失或格式不对时按游客处理"""
        if not isinstance(value, dict):
            value = GuestAccount().profile
        return profile_text(value)

    @staticmethod
    def _player_name(value):
        if isinstance(value, dict) and "name" in value:
            return value["name"]
        return GuestAccount().name

    def _recording_text(self, data):
        result = data.get("result") or "未终局"
        return "{}  {} 对 {}  {}  {}".format(data.get("game_name") or data.get("game"),
                                             self._player_name(data.get("black")),
                                             self._player_name(data.get("white")), result, data.get("saved_at", ""))

    def _settle(self):
        """对局结束时结算一次战绩并写回账号文件，重复调用不再结算"""
        if self._settled or not self._game.finished:
            return
        self._settled = True
        winner = self._game.winner
        for stone, player in self._players.items():
            player.settle(winner is stone)
        self._accounts.save()

    def _require_game(self):
        if self._game is None:
            raise RuntimeError("当前没有对局，请先开始游戏")

    def _require_active_game(self):
        self._require_game()
        if self._game.finished:
            raise RuntimeError("对局已结束，请重新开始游戏")
