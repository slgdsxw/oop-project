"""客户端：控制台命令循环、指令分发与程序入口"""

import re
import time

from board import Position, Stone
from console_ui import (GAME_COMMANDS, REPLAY_COMMANDS, BoardComponent, HintComponent, PlayerComponent,
                        ReplayComponent, ScreenBuilder, StatusComponent, TitleComponent)
from controller import GameController


class ConsoleClient:
    """控制台客户端：把一行输入分发给对应指令，并渲染界面"""

    SEATS = {"black": Stone.BLACK, "white": Stone.WHITE}
    SIDE_PATTERN = re.compile(r"human|ai\d?")  # 对战方取值：human 或 ai 加等级
    PAUSE = 0.3  # 自动对局、自动播放时每步的间隔（秒）

    def __init__(self, controller):
        self.controller = controller
        self.hint = HintComponent(GAME_COMMANDS)
        # 对局界面与回放界面由同一批组件类搭配而成
        self.screen = (ScreenBuilder()
                       .add(TitleComponent("=== 棋类对战平台 ==="))
                       .add(PlayerComponent())
                       .add(StatusComponent())
                       .add(BoardComponent())
                       .add(self.hint)
                       .build())
        self.replay_screen = (ScreenBuilder()
                              .add(TitleComponent("=== 录像回放 ==="))
                              .add(PlayerComponent())
                              .add(ReplayComponent())
                              .add(StatusComponent())
                              .add(BoardComponent())
                              .add(HintComponent(REPLAY_COMMANDS))
                              .build())
        self._running = False
        self._reported = None
        self._replay = None

    def run(self):
        """主循环：读入一行、处理、打印消息并重新渲染，Ctrl+C 退出"""
        self._running = True
        print(self._render())
        while self._running:
            try:
                line = input("回放> " if self._replay else "> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            try:
                messages = self.handle(line)
            except KeyboardInterrupt:
                messages = ["[已中断]"]
            except (ValueError, RuntimeError) as e:
                messages = ["[错误] {}".format(e)]
            print("\n".join(messages))
            print(self._render())

    def stop(self):
        self._running = False

    def handle(self, line):
        """分发指令；AI 对 AI 时空行等于单步"""
        if self._replay is not None:
            return self._handle_replay(line)
        parts = line.split()
        if not parts:
            if not self.controller.ai_vs_ai():
                raise ValueError("请输入指令")
            parts = ["step"]
        name = parts[0].lower()
        handlers = {
            "start": self._cmd_start,
            "register": self._cmd_register,
            "login": self._cmd_login,
            "logout": self._cmd_logout,
            "place": self._cmd_place,
            "pass": self._cmd_pass,
            "undo": self._cmd_undo,
            "resign": self._cmd_resign,
            "step": self._cmd_step,
            "run": self._cmd_run,
            "save": self._cmd_save,
            "load": self._cmd_load,
            "replay": self._cmd_replay,
            "records": self._cmd_records,
            "restart": self._cmd_restart,
            "hint": self._cmd_hint,
            "quit": self._cmd_quit,
        }
        handler = handlers.get(name)
        if handler is None:
            raise ValueError("无法识别的指令：{}（输入 hint 查看帮助）".format(name))
        return self._complete(handler(parts[1:]))

    def _handle_replay(self, line):
        """回放模式下的指令分发，空行等于下一步"""
        parts = line.split()
        if not parts:
            parts = ["next"]
        handlers = {
            "next": self._cmd_next,
            "n": self._cmd_next,
            "prev": self._cmd_prev,
            "p": self._cmd_prev,
            "auto": self._cmd_auto,
            "exit": self._cmd_exit,
            "quit": self._cmd_quit,
        }
        handler = handlers.get(parts[0].lower())
        if handler is None:
            raise ValueError("回放模式中可用指令：next / prev / auto / exit")
        return handler(parts[1:])

    def _complete(self, messages):
        """指令执行后的统一收尾：附加对局提示、让 AI 自动应手、对局结束时提示已结算"""
        notice = self.controller.take_notice()
        if notice:
            messages.append(notice)
        messages.extend(self._auto_reply())
        game = self.controller.game
        if game is not None and game.finished and game is not self._reported:
            self._reported = game
            messages.append("对局结束，已结算双方战绩")
        return messages

    def _auto_reply(self):
        """玩家对 AI 时，让 AI 把该它走的棋走完"""
        messages = []
        if self.controller.ai_vs_ai():
            return messages
        while self.controller.ai_to_move():
            messages.append(self._describe(self.controller.play_ai_move()))
            notice = self.controller.take_notice()
            if notice:
                messages.append(notice)
        return messages

    def _describe(self, record):
        player = self.controller.player_of(record.stone).display_text
        action = "虚着" if record.position is None else "落子 ({})".format(record.position.text)
        return "{} 执{}方{}".format(player, record.stone.symbol(), action)

    def _cmd_start(self, args):
        """开始对局：start <类型> [大小] [黑方] [白方]"""
        usage = "用法：start <gomoku|go|reversi> [大小] [黑方] [白方]"
        if not 1 <= len(args) <= 4:
            raise ValueError(usage)
        game_type = args[0].lower()
        rest = args[1:]
        size = None
        if rest and not self.SIDE_PATTERN.fullmatch(rest[0].lower()):
            try:
                size = int(rest[0])
            except ValueError:
                raise ValueError("棋盘大小必须是整数")
            rest = rest[1:]
        if len(rest) > 2:
            raise ValueError(usage)
        levels = [self._level_arg(side) for side in rest + ["human"] * (2 - len(rest))]
        game = self.controller.new_game(game_type, size, *levels)
        return ["已开始{}对局，棋盘 {}x{}".format(game.game_name(), game.board.size, game.board.size)]

    def _level_arg(self, side):
        if side.lower() == "human":
            return None
        match = re.fullmatch(r"ai(\d)", side.lower())
        if match is None:
            raise ValueError("对战方应为 human 或 ai 加等级，例如 ai1、ai2")
        return int(match.group(1))

    def _cmd_register(self, args):
        if len(args) != 2:
            raise ValueError("用法：register <用户名> <密码>")
        self.controller.register(args[0], args[1])
        return ["注册成功，可用 login 登录"]

    def _cmd_login(self, args):
        if len(args) != 3:
            raise ValueError("用法：login <black|white> <用户名> <密码>")
        stone = self._seat_arg(args[0])
        player = self.controller.login(stone, args[1], args[2])
        return ["已登录：{}方 {}".format(stone.label, player.display_text)]

    def _cmd_logout(self, args):
        if len(args) != 1:
            raise ValueError("用法：logout <black|white>")
        stone = self._seat_arg(args[0])
        self.controller.logout(stone)
        return ["{}方已退出登录".format(stone.label)]

    def _seat_arg(self, text):
        stone = self.SEATS.get(text.lower())
        if stone is None:
            raise ValueError("方位应为 black 或 white")
        return stone

    def _cmd_place(self, args):
        if len(args) != 2:
            raise ValueError("用法：place <行> <列>")
        game = self.controller.game
        size = game.board.size if game else None
        pos = Position.parse(args[0] + "," + args[1], size)
        self.controller.place(pos)
        return ["落子成功：{} {}".format(args[0], args[1])]

    def _cmd_pass(self, args):
        self.controller.pass_move()
        return ["已虚着，轮到对方行棋"]

    def _cmd_undo(self, args):
        plies = self.controller.undo()
        if plies > 1:
            return ["已悔棋一步，并撤回了AI的应手"]
        return ["已悔棋一步"]

    def _cmd_resign(self, args):
        stone = self.controller.resign()
        return ["执{}方投子认负，对局结束".format(stone.symbol())]

    def _cmd_step(self, args):
        if not self.controller.ai_to_move():
            raise RuntimeError("当前不是AI行棋")
        return [self._describe(self.controller.play_ai_move())]

    def _cmd_run(self, args):
        """AI 对 AI 时自动下完，每步间隔 PAUSE 秒便于观看"""
        if not self.controller.ai_vs_ai():
            raise RuntimeError("自动对局仅用于 AI-AI 对战")
        played = 0
        while self.controller.ai_to_move():
            messages = self._complete(self._cmd_step(args))
            played += 1
            if not self.controller.ai_to_move():
                messages.append("自动对局结束，共 {} 步".format(played))
                return messages
            print("\n".join(messages))
            print(self._render())
            time.sleep(self.PAUSE)
        raise RuntimeError("对局已结束")

    def _cmd_save(self, args):
        """保存录像；省略路径时归入登录账号，可能同时属于多位玩家"""
        if len(args) > 1:
            raise ValueError("用法：save [文件路径]")
        paths = self.controller.save(args[0] if args else None)
        if args:
            return ["局面已保存到 {}".format(paths[0])]
        return ["录像已保存到 {}".format("、".join(paths))]

    def _cmd_records(self, args):
        lines = []
        for name, items in self.controller.recordings():
            lines.append("{} 的录像：".format(name))
            if items:
                lines.extend("  {}  {}".format(path, text) for path, text in items)
            else:
                lines.append("  （暂无录像）")
        return lines

    def _cmd_load(self, args):
        if len(args) != 1:
            raise ValueError("用法：load <文件路径>")
        game = self.controller.load(args[0])
        self._reported = game
        return ["已读取存档：{}".format(game.game_name())]

    def _cmd_replay(self, args):
        """进入回放模式，直到 exit"""
        if len(args) != 1:
            raise ValueError("用法：replay <文件路径>")
        self._replay = self.controller.open_replay(args[0])
        return ["进入回放：{}，共 {} 手".format(self._replay.game.game_name(), self._replay.total)]

    def _cmd_next(self, args):
        if not self._replay.has_next:
            raise RuntimeError("已经是最后一手")
        return [self._replay.next()]

    def _cmd_prev(self, args):
        if not self._replay.has_prev:
            raise RuntimeError("已经是初始局面")
        return [self._replay.prev()]

    def _cmd_auto(self, args):
        """自动播放到最后一手"""
        if not self._replay.has_next:
            raise RuntimeError("已经播放到最后一手")
        while True:
            line = self._replay.next()
            if not self._replay.has_next:
                return [line]
            print(line)
            print(self._render())
            time.sleep(self.PAUSE)

    def _cmd_exit(self, args):
        self._replay = None
        return ["已退出回放"]

    def _cmd_restart(self, args):
        self.controller.restart()
        return ["已重新开始对局"]

    def _cmd_hint(self, args):
        self.hint.toggle()
        if self.hint.visible:
            return ["操作提示已显示"]
        return ["操作提示已隐藏，输入 hint 可重新显示"]

    def _cmd_quit(self, args):
        self.stop()
        return ["再见"]

    def _render(self):
        if self._replay is not None:
            return self.replay_screen.render(self._replay_context())
        return self.screen.render(self._context())

    def _replay_context(self):
        replayer = self._replay
        return {
            "game": replayer.game,
            "replay": replayer,
            "black": replayer.player_text(Stone.BLACK),
            "white": replayer.player_text(Stone.WHITE),
        }

    def _context(self):
        game = self.controller.game
        tip = ""
        if game is not None and not game.finished and self.controller.ai_vs_ai():
            tip = "AI-AI 对战，按回车单步行棋，run 自动下完"
        return {
            "game": game,
            "black": self.controller.player_of(Stone.BLACK).display_text,
            "white": self.controller.player_of(Stone.WHITE).display_text,
            "tip": tip,
        }


def main():
    ConsoleClient(GameController()).run()


if __name__ == "__main__":
    main()
