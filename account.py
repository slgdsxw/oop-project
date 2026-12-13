import hashlib
import hmac
import json
import os
import re
from abc import ABC, abstractmethod

PBKDF2_ROUNDS = 100000
RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL"}
RESERVED_NAMES |= {"COM{}".format(i) for i in range(1, 10)}
RESERVED_NAMES |= {"LPT{}".format(i) for i in range(1, 10)}


class Account(ABC):
    @property
    @abstractmethod
    def name(self):
        pass

    @property
    @abstractmethod
    def record_text(self):
        pass

    @property
    def profile(self):
        return {"name": self.name, "record": self.record_text}

    @property
    @abstractmethod
    def is_registered(self):
        pass

    @abstractmethod
    def apply_result(self, won):
        pass


class RegisteredAccount(Account):
    def __init__(self, username, salt, digest, played=0, wins=0):
        self.username = username
        self._salt = salt
        self._digest = digest
        self.played = played
        self.wins = wins

    @classmethod
    def create(cls, username, password):
        salt = os.urandom(16)
        return cls(username, salt, cls._digest_of(salt, password))

    @classmethod
    def from_dict(cls, username, data):
        played, wins = data["played"], data["wins"]
        if not isinstance(played, int) or not isinstance(wins, int) or not 0 <= wins <= played:
            raise ValueError("战绩数据不合法")
        return cls(username, bytes.fromhex(data["salt"]), bytes.fromhex(data["digest"]), played, wins)

    @property
    def name(self):
        return self.username

    @property
    def record_text(self):
        return "{}战 {}胜".format(self.played, self.wins)

    @property
    def is_registered(self):
        return True

    def verify(self, password):
        return hmac.compare_digest(self._digest, self._digest_of(self._salt, password))

    def apply_result(self, won):
        self.played += 1
        if won:
            self.wins += 1

    def to_dict(self):
        return {
            "salt": self._salt.hex(),
            "digest": self._digest.hex(),
            "played": self.played,
            "wins": self.wins,
        }

    @staticmethod
    def _digest_of(salt, password):
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS)


class GuestAccount(Account):
    @property
    def name(self):
        return "游客"

    @property
    def record_text(self):
        return "未登录"

    @property
    def is_registered(self):
        return False

    def apply_result(self, won):
        pass


class AccountStore:
    NAME_PATTERN = re.compile(r"\w{1,16}")
    PASSWORD_PATTERN = re.compile(r"\S{1,32}")

    def __init__(self, path="accounts.json"):
        self._path = path
        self._accounts = None

    def register(self, username, password):
        if not self.NAME_PATTERN.fullmatch(username) or username.upper() in RESERVED_NAMES:
            raise ValueError("用户名须为 1-16 位字母、数字、下划线或汉字")
        if not self.PASSWORD_PATTERN.fullmatch(password):
            raise ValueError("密码须为 1-32 位不含空白的字符")
        accounts = self._load()
        if username in accounts:
            raise ValueError("用户名已存在")
        account = RegisteredAccount.create(username, password)
        accounts[username] = account
        self._write(accounts)
        return account

    def login(self, username, password):
        account = self._load().get(username)
        if account is None or not account.verify(password):
            raise ValueError("用户名或密码错误")
        return account

    def save(self):
        accounts = self._load()
        if accounts:
            self._write(accounts)

    def _load(self):
        if self._accounts is None:
            self._accounts = self._read()
        return self._accounts

    def _read(self):
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            return {name: RegisteredAccount.from_dict(name, item) for name, item in raw.items()}
        except FileNotFoundError:
            return {}
        except OSError as e:
            raise RuntimeError("账号文件无法读取：{}".format(e))
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            raise RuntimeError("账号文件已损坏：{}".format(e))

    def _write(self, accounts):
        data = {name: account.to_dict() for name, account in accounts.items()}
        try:
            with open(self._path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except OSError as e:
            raise RuntimeError("账号文件写入失败：{}".format(e))
