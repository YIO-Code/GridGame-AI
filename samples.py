import random
import numpy as np
import game
from encoding import MOVES, encode

def collect(folder):
    features, labels, ends = [], [], []
    skipped = 0
    for seed in range(20000,40000):
        random.seed(seed)
        chooser = random.Random(seed+100000)
        game.reset()
        for _ in range(500):
            state = game.get_state()
            before = list(game.enemies)
            action = chooser.choice(game.get_actions())
            game.step(action)
            after = game.get_state()
            # A player entering an occupied cell ends the turn before enemies act.
            stopped = after["player"] in state["enemies"]
            for i, enemy in enumerate(before):
                if stopped:
                    skipped += 1
                    continue
                if enemy not in game.enemies:
                    label = 4
                else:
                    r,c = state["enemies"][i]
                    label = MOVES[enemy.row-r,enemy.col-c]
                    stopped = (enemy.row,enemy.col) == after["player"]
                features.append(encode(state, i, action))
                labels.append(label)
            if after["status"] != "playing":
                break
        ends.append(len(labels))
    X = np.stack(features)
    Y = np.eye(6,dtype=np.uint8)[labels]
    np.savez_compressed(folder/"samples.npz", X=X, Y=Y, episode_ends=ends, seeds=np.arange(20000,40000))
    return X,Y,ends[9999],skipped
