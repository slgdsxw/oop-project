from abc import ABC, abstractmethod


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
    def display_text(self):
        return "{}（{}）".format(self.name, self.record_text)

    def settle(self, won):
        self._account.apply_result(won)


class HumanPlayer(Player):
    @property
    def name(self):
        return self._account.name

    @property
    def record_text(self):
        return self._account.record_text
