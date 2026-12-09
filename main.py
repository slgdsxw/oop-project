from board import Position, Stone
from console_ui import (BoardComponent, HintComponent, PlayerComponent, ScreenBuilder, StatusComponent,
                        TitleComponent)
from controller import GameController


class ConsoleClient:
    SEATS = {"black": Stone.BLACK, "white": Stone.WHITE}

    def __init__(self, controller):
        self.controller = controller
        self.hint = HintComponent()
        self.screen = (ScreenBuilder()
                       .add(TitleComponent("=== 棋类对战平台 ==="))
                       .add(PlayerComponent())
                       .add(StatusComponent())
                       .add(BoardComponent())
                       .add(self.hint)
                       .build())
        self._running = False
        self._reported = None

    def run(self):
        self._running = True
        print(self._render())
        while self._running:
            try:
                line = input("> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            try:
                message = self.handle(line)
            except (ValueError, RuntimeError) as e:
                print("[错误] {}".format(e))
                continue
            if message:
                print(message)
            print(self._render())

    def stop(self):
        self._running = False

    def handle(self, line):
        parts = line.split()
        if not parts:
            raise ValueError("请输入指令")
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
            "save": self._cmd_save,
            "load": self._cmd_load,
            "restart": self._cmd_restart,
            "hint": self._cmd_hint,
            "quit": self._cmd_quit,
        }
        handler = handlers.get(name)
        if handler is None:
            raise ValueError("无法识别的指令：{}（输入 hint 查看帮助）".format(name))
        message = handler(parts[1:])
        game = self.controller.game
        if message and game is not None and game.notice:
            message += "\n" + game.notice
        if game is not None and game.finished and game is not self._reported:
            self._reported = game
            message = (message + "\n" if message else "") + "对局结束，已结算双方战绩"
        return message

    def _cmd_start(self, args):
        if not 1 <= len(args) <= 2:
            raise ValueError("用法：start <gomoku|go|reversi> [大小]")
        game_type = args[0].lower()
        size = None
        if len(args) == 2:
            try:
                size = int(args[1])
            except ValueError:
                raise ValueError("棋盘大小必须是整数")
        game = self.controller.new_game(game_type, size)
        return "已开始{}对局，棋盘 {}x{}".format(game.game_name(), game.board.size, game.board.size)

    def _cmd_register(self, args):
        if len(args) != 2:
            raise ValueError("用法：register <用户名> <密码>")
        self.controller.register(args[0], args[1])
        return "注册成功，可用 login 登录"

    def _cmd_login(self, args):
        if len(args) != 3:
            raise ValueError("用法：login <black|white> <用户名> <密码>")
        stone = self._seat_arg(args[0])
        player = self.controller.login(stone, args[1], args[2])
        return "已登录：{}方 {}".format(stone.label, player.display_text)

    def _cmd_logout(self, args):
        if len(args) != 1:
            raise ValueError("用法：logout <black|white>")
        stone = self._seat_arg(args[0])
        self.controller.logout(stone)
        return "{}方已退出登录".format(stone.label)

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
        return "落子成功：{} {}".format(args[0], args[1])

    def _cmd_pass(self, args):
        self.controller.pass_move()
        return "已虚着，轮到对方行棋"

    def _cmd_undo(self, args):
        self.controller.undo()
        return "已悔棋一步"

    def _cmd_resign(self, args):
        game = self.controller.game
        stone = game.current_stone
        self.controller.resign(stone)
        return "执{}方投子认负，对局结束".format(stone.symbol())

    def _cmd_save(self, args):
        if len(args) != 1:
            raise ValueError("用法：save <文件路径>")
        self.controller.save(args[0])
        return "局面已保存到 {}".format(args[0])

    def _cmd_load(self, args):
        if len(args) != 1:
            raise ValueError("用法：load <文件路径>")
        game = self.controller.load(args[0])
        self._reported = game
        return "已读取存档：{}".format(game.game_name())

    def _cmd_restart(self, args):
        self.controller.restart()
        return "已重新开始对局"

    def _cmd_hint(self, args):
        self.hint.toggle()
        if self.hint.visible:
            return "操作提示已显示"
        return "操作提示已隐藏，输入 hint 可重新显示"

    def _cmd_quit(self, args):
        self.stop()
        return "再见"

    def _render(self):
        return self.screen.render({
            "game": self.controller.game,
            "black": self.controller.seat(Stone.BLACK).display_text,
            "white": self.controller.seat(Stone.WHITE).display_text,
        })


def main():
    ConsoleClient(GameController()).run()


if __name__ == "__main__":
    main()
