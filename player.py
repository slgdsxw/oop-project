"""对局参与者：人类玩家与 AI 玩家实现同一接口，平台无需区分二者"""

from abc import ABC, abstractmethod

from account import GuestAccount


def profile_text(profile):
    """把档案格式化为界面显示文本"""
    return "{}（{}）".format(profile["name"], profile["record"])


class Player(ABC):
    """参与者抽象基类：名称、战绩与档案对人类和 AI 统一"""

    def __init__(self, account):
        self._account = account

    @property
    def account(self):
        return self._account

    @property
    @abstractmethod
    def name(self):
        pass

    @property
    @abstractmethod
    def record_text(self):
        pass

    @property
    def is_ai(self):
        """是否由程序自动行棋"""
        return False

    @property
    def profile(self):
        """写入录像的参与者档案"""
        return {"name": self.name, "record": self.record_text}

    @property
    def display_text(self):
        """界面显示文本：名称（战绩）"""
        return profile_text(self.profile)

    def settle(self, won):
        """终局结算战绩，won 为真记一场胜利"""
        self._account.apply_result(won)


class HumanPlayer(Player):
    """人类玩家：名称与战绩来自所登录的账号，未登录即游客"""

    @property
    def name(self):
        return self._account.name

    @property
    def record_text(self):
        return self._account.record_text


class AIPlayer(Player):
    """AI 玩家（适配器）：把 AI 策略包装成参与者，名称固定为 AI，战绩位置显示等级"""

    def __init__(self, strategy, level):
        super().__init__(GuestAccount())
        self._strategy = strategy
        self.level = level

    @property
    def name(self):
        return "AI"

    @property
    def record_text(self):
        return "{}级".format(self.level)

    @property
    def is_ai(self):
        return True

    def choose(self, game):
        """让策略选择落点，None 表示虚着"""
        return self._strategy.choose(game)
