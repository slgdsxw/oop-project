import unicodedata
from abc import ABC, abstractmethod

from board import Stone


class UIComponent(ABC):
    @abstractmethod
    def render(self, context):
        pass


class TitleComponent(UIComponent):
    def __init__(self, text):
        self._text = text

    def render(self, context):
        return [self._text]


class PlayerComponent(UIComponent):
    def render(self, context):
        if context.get("game") is None:
            return []
        return ["黑方：{}    白方：{}".format(context.get("black", ""), context.get("white", ""))]


class StatusComponent(UIComponent):
    def render(self, context):
        game = context.get("game")
        if game is None:
            return ["当前没有对局"]
        if game.finished:
            return ["对局已结束：{}".format(game.result_text)]
        return ["轮到执{}方行棋（{}）".format(game.current_stone.symbol(), game.current_stone.label)]


class BoardComponent(UIComponent):
    def render(self, context):
        game = context.get("game")
        if game is None:
            return []
        board = game.board
        lines = ["    " + " ".join("{:>2}".format(c + 1) for c in range(board.size))]
        for r in range(board.size):
            row = "{:>3} ".format(r + 1)
            row += " ".join(board.get(r, c).symbol() for c in range(board.size))
            lines.append(row)
        return lines


class ReplayComponent(UIComponent):
    def render(self, context):
        replayer = context.get("replay")
        if replayer is None:
            return []
        lines = ["{}    进度 {}/{}".format(replayer.describe(), replayer.index, replayer.total)]
        game = context.get("game")
        if game.notice:
            lines.append(game.notice)
        return lines


GAME_COMMANDS = (
    ("start <类型> [大小] [黑方] [白方]", "开始对局；黑方/白方默认 human，可设为 ai1、ai2"),
    ("register <用户名> <密码>", "注册账号"),
    ("login <方位> <用户名> <密码>", "登录到 black 或 white 方位"),
    ("logout <方位>", "退出登录"),
    ("place <行> <列>", "在指定位置落子"),
    ("pass", "虚着（仅围棋）"),
    ("undo", "悔棋一步"),
    ("resign", "投子认负"),
    ("run", "AI-AI 对战中自动下完"),
    ("save [文件路径]", "保存局面与录像，省略路径时归入登录账号"),
    ("load <文件路径>", "读取存档继续对局"),
    ("records", "查看登录账号的录像"),
    ("replay <文件路径>", "回放录像"),
    ("restart", "重新开始当前对局"),
    ("hint", "隐藏/显示操作提示"),
    ("quit", "退出程序"),
)

REPLAY_COMMANDS = (
    ("next", "下一步（直接回车同样有效）"),
    ("prev", "上一步"),
    ("auto", "自动播放"),
    ("exit", "退出回放"),
)


class HintComponent(UIComponent):
    def __init__(self, commands):
        self._commands = commands
        self._indent = max(self._width(usage) for usage, _ in commands) + 4
        self._visible = True

    def toggle(self):
        self._visible = not self._visible

    @property
    def visible(self):
        return self._visible

    def render(self, context):
        if not self._visible:
            return []
        lines = ["可用指令："]
        game = context.get("game")
        if game is not None:
            lines.append("  当前对局：{}".format(game.game_name()))
            if context.get("tip"):
                lines.append("  " + context["tip"])
        for usage, description in self._commands:
            lines.append("  {}{}".format(self._pad(usage), description))
        return lines

    def _pad(self, text):
        return text + " " * max(1, self._indent - self._width(text))

    @staticmethod
    def _width(text):
        return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


class ScreenBuilder:
    def __init__(self):
        self._components = []

    def add(self, component):
        self._components.append(component)
        return self

    def build(self):
        return Screen(self._components)


class Screen:
    def __init__(self, components):
        self._components = components

    def render(self, context):
        lines = []
        for component in self._components:
            rendered = component.render(context)
            if rendered:
                lines.extend(rendered)
                lines.append("")
        return "\n".join(lines).rstrip()
