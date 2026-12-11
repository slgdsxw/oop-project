from abc import ABC, abstractmethod

from account import GuestAccount


def profile_text(profile):
    return "{}（{}）".format(profile["name"], profile["record"])


class Player(ABC):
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
        return False

    @property
    def profile(self):
        return {"name": self.name, "record": self.record_text}

    @property
    def display_text(self):
        return profile_text(self.profile)

    def settle(self, won):
        self._account.apply_result(won)


class HumanPlayer(Player):
    @property
    def name(self):
        return self._account.name

    @property
    def record_text(self):
        return self._account.record_text


class AIPlayer(Player):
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
        return self._strategy.choose(game)
