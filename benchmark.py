import argparse
import random
import time
from collections import Counter

from ai import AIFactory
from board import Stone
from controller import GameFactory

MATCHUPS = (("gomoku", 15, "五子棋"), ("reversi", 8, "黑白棋"))


def play(game_type, size, levels, seed):
    random.seed(seed)
    game = GameFactory.create(game_type, size)
    strategies = {Stone.BLACK: AIFactory.create(game_type, levels[0]),
                  Stone.WHITE: AIFactory.create(game_type, levels[1])}
    while not game.finished:
        move = strategies[game.current_stone].choose(game)
        if move is None:
            game.pass_move()
        else:
            game.place(move)
    return game.winner


def compare(game_type, size, name, rounds):
    table = Counter()
    start = time.time()
    for seed in range(rounds):
        for levels in ((2, 1), (1, 2)):
            winner = play(game_type, size, levels, seed)
            strong = Stone.BLACK if levels[0] == 2 else Stone.WHITE
            if winner is None:
                table["平"] += 1
            elif winner is strong:
                table["胜"] += 1
            else:
                table["负"] += 1
    total = 2 * rounds
    print("{} {}x{}  二级AI 对 一级AI  {} 局：胜 {}  负 {}  平 {}  胜率 {:.1f}%  用时 {:.1f}s".format(
        name, size, size, total, table["胜"], table["负"], table["平"],
        100.0 * table["胜"] / total, time.time() - start))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-n", "--rounds", type=int, default=50)
    args = parser.parse_args()
    for game_type, size, name in MATCHUPS:
        compare(game_type, size, name, args.rounds)


if __name__ == "__main__":
    main()
