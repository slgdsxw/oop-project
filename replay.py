import json
import os
from datetime import datetime

from board import Position, Stone


class RecordStore:
    def __init__(self, root="replays"):
        self._root = root

    def load(self, path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except OSError as e:
            raise RuntimeError("读取存档失败：{}".format(e))
        except json.JSONDecodeError:
            raise RuntimeError("存档文件格式不合法")
        if not isinstance(data, dict):
            raise RuntimeError("存档文件格式不合法")
        return data

    def save(self, data, path):
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except OSError as e:
            raise RuntimeError("保存局面失败：{}".format(e))
        return path

    def save_for(self, data, username):
        folder = os.path.join(self._root, username)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        serial = 0
        path = os.path.join(folder, stamp + ".json")
        while os.path.exists(path):
            serial += 1
            path = os.path.join(folder, "{}-{}.json".format(stamp, serial))
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as e:
            raise RuntimeError("保存局面失败：{}".format(e))
        self.save(data, path)
        return path

    def list_for(self, username):
        folder = os.path.join(self._root, username)
        if not os.path.isdir(folder):
            return []
        recordings = []
        for name in sorted(os.listdir(folder), reverse=True):
            path = os.path.join(folder, name)
            if name.endswith(".json") and os.path.isfile(path):
                try:
                    recordings.append((path, self.load(path)))
                except RuntimeError:
                    continue
        return recordings


class Replayer:
    def __init__(self, game, records, players):
        self._opening = game
        self._players = players
        self._moves = [(Stone[item["stone"]], self._position(item["pos"])) for item in records]
        self._index = 0
        self._game = game.clone()

    @staticmethod
    def _position(pos):
        return None if pos is None else Position(pos[0], pos[1])

    @property
    def game(self):
        return self._game

    @property
    def total(self):
        return len(self._moves)

    @property
    def index(self):
        return self._index

    @property
    def has_next(self):
        return self._index < self.total

    @property
    def has_prev(self):
        return self._index > 0

    def player_text(self, stone):
        return self._players[stone]

    def next(self):
        return self.seek(self._index + 1)

    def prev(self):
        return self.seek(self._index - 1)

    def seek(self, index):
        index = max(0, min(index, self.total))
        game = self._opening.clone()
        for number in range(index):
            self._apply(game, number)
        self._index = index
        self._game = game
        return self.describe()

    def describe(self):
        if self._index == 0:
            return "初始局面"
        stone, position = self._moves[self._index - 1]
        action = "虚着" if position is None else "落子 ({})".format(position.text)
        return "第 {} 手：执{}方{}".format(self._index, stone.symbol(), action)

    def _apply(self, game, number):
        stone, position = self._moves[number]
        try:
            if game.finished or game.current_stone is not stone:
                raise ValueError("行棋方与记录不符")
            if position is None:
                game.pass_move()
            else:
                game.place(position)
        except (ValueError, RuntimeError) as e:
            raise ValueError("录像第 {} 手不合法：{}".format(number + 1, e))
