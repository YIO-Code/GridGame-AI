import numpy as np
def encode_state(state):
    stage = np.zeros((10, 10), dtype=int)

    # 玩家位置
    r, c = state["player"]
    stage[r, c] = 1

    # 敌人位置
    for r, c in state["enemies"]:
        stage[r, c] = -1

    # 障碍物位置
    for r, c in state["obstacles"]:
        stage[r, c] = -2

    status_dict = {
        "playing": 0,
        "dead": -1,
        "cleared": 1
    }

    if state["status"] not in status_dict:
        raise ValueError("未知游戏状态")

    status = np.array([status_dict[state["status"]]])
    score = np.array([state["score"]])

    return [stage, score, status]






from game import DIRECTIONS,ROWS,COLS

def legal_results(state, action):
    """Enumerate successors for a legal action, preserving enemy turn order."""
    kind, dr, dc = action
    row, col = state["player"]
    enemies = list(state["enemies"])
    walls = state["obstacles"]
    score = state["score"]
    if kind == "move":
        row += dr
        col += dc
    else:
        r, c = row + dr, col + dc
        while 0 <= r < ROWS and 0 <= c < COLS and (r, c) not in walls:
            if (r, c) in enemies:
                enemies.remove((r, c))
                score += 1
                break
            r += dr
            c += dc
    player = row, col

    def result(status):
        return dict(state, player=player, enemies=enemies.copy(), score=score,
                    facing=(dr, dc), status=status)

    def advance(index):
        if index == len(enemies):
            yield result("playing" if enemies else "cleared")
            return
        r, c = enemies[index]
        distance = abs(r - row) + abs(c - col)
        choices = []
        for vr, vc in DIRECTIONS:
            target = r + vr, c + vc
            if (abs(target[0] - row) + abs(target[1] - col) < distance
                    and target not in walls and target not in enemies):
                choices.append(target)
        for target in choices or [(r, c)]:
            enemies[index] = target
            if target == player:
                yield result("dead")
            else:
                yield from advance(index + 1)
        enemies[index] = r, c

    if player in enemies:
        yield result("dead")
    else:
        yield from advance(0)



PENALTY=10


def vector(state):
    return np.concatenate([p.ravel() for p in encode_state(state)])

def features(v, a):
    return np.r_[v, int(a[0] == "shoot"), a[1], a[2]]

def adjusted(state):
    y = vector(state)
    if state["status"] == "dead":
        y[100] -= PENALTY
    return y



CLASSES = ["up", "down", "left", "right", "dead", "stay"]
MOVES = {(-1,0):0, (1,0):1, (0,-1):2, (0,1):3, (0,0):5}

def encode(state, index, action):
    row, col = state["enemies"][index]
    def relative(position):
        r, c = position
        return [1, c-col, r-row]
    others = [pos for i,pos in enumerate(state["enemies"]) if i != index]
    walls = sorted(state["obstacles"])
    data = [relative(pos) for pos in others] + [[0]*3]*(5-len(others))
    data.append(relative(state["player"]))
    data.extend(relative(pos) for pos in walls)
    data.extend([[0]*3]*(10-len(walls)))
    kind, dr, dc = action
    data.append([{"move": 0, "shoot": 1}[kind], dr, dc])
    return np.asarray(data, dtype=np.int8).reshape(51)

