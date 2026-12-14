
import random
import time

# 只有打开图形窗口时才导入 pygame
def now_ms():
    return int(time.monotonic() * 1000)

# ============================================================
# 一、基础设置
# ============================================================

ROWS = 10
COLS = 10
CELL = 60

WIDTH = COLS * CELL
HEIGHT = ROWS * CELL

FPS = 60

# 动画持续时间（毫秒）
ANIMATION_MS = 150

# 射击特效持续时间
SHOT_MS = 120

# 四个移动方向
# (行变化量, 列变化量)
DIRECTIONS = [
    (-1, 0),  # 上
    (1, 0),   # 下
    (0, -1),  # 左
    (0, 1)    # 右
]

# 颜色
BG_COLOR = (30, 30, 30)
GRID_COLOR = (80, 80, 80)
PLAYER_COLOR = (40, 130, 255)
ENEMY_COLOR = (230, 50, 50)
OBSTACLE_COLOR = (110, 110, 110)
SHOT_COLOR = (255, 220, 60)

# ============================================================
# 二、敌人类
# ============================================================

class Enemy:

    def __init__(self, row, col):

        self.row = row
        self.col = col

        self.color = ENEMY_COLOR

        # 动画起点和终点
        self.anim_start = (row, col)
        self.anim_end = (row, col)

    # --------------------------------------------------------
    # 敌人 AI：向玩家移动
    # --------------------------------------------------------

    def move_towards(self, player, obstacles, occupied):

        # 计算当前曼哈顿距离
        old_distance = (
            abs(self.row - player.row)
            + abs(self.col - player.col)
        )

        candidates = []

        # 遍历四个方向
        for dr, dc in DIRECTIONS:

            new_row = self.row + dr
            new_col = self.col + dc

            # 判断是否超出地图
            if not (0 <= new_row < ROWS and
                    0 <= new_col < COLS):
                continue

            # 计算移动后的曼哈顿距离
            new_distance = (
                abs(new_row - player.row)
                + abs(new_col - player.col)
            )

            # 只保留能够缩短距离的方向
            if new_distance < old_distance:

                candidates.append((new_row, new_col))

        # 随机打乱可行方向的优先级
        random.shuffle(candidates)

        # 按照随机顺序依次尝试
        for new_row, new_col in candidates:

            # 如果有障碍物，尝试下一个方向
            if (new_row, new_col) in obstacles:
                continue

            # 如果有其他敌人，尝试下一个方向
            if (new_row, new_col) in occupied:
                continue

            # 找到第一个可行方向，执行移动
            self.row = new_row
            self.col = new_col

            return

        # 如果所有方向都不可行，则不移动

    # --------------------------------------------------------
    # 绘制敌人
    # --------------------------------------------------------

    def draw(self, screen, x, y):

        # 绘制敌人主体
        pygame.draw.circle(
            screen,
            self.color,
            (int(x), int(y)),
            21
        )

        # 绘制眼睛
        pygame.draw.circle(
            screen, (30, 30, 30),
            (int(x - 7), int(y - 4)), 3
        )

        pygame.draw.circle(
            screen, (30, 30, 30),
            (int(x + 7), int(y - 4)), 3
        )


# ============================================================
# 三、玩家类
# ============================================================

class Player:

    def __init__(self, row, col):

        self.row = row
        self.col = col

        # 初始朝向
        self.facing = (-1, 0)

    # --------------------------------------------------------
    # 绘制玩家
    # --------------------------------------------------------

    def draw(self, screen, x, y):

        # 玩家主体
        pygame.draw.circle(
            screen,
            PLAYER_COLOR,
            (int(x), int(y)),
            22
        )

        # 根据朝向绘制白色标记
        dr, dc = self.facing

        eye_x = int(x + dc * 12)
        eye_y = int(y + dr * 12)

        pygame.draw.circle(
            screen,
            (255, 255, 255),
            (eye_x, eye_y),
            5
        )


# ============================================================
# 四、初始化游戏
# ============================================================

def reset_game():

    global player, enemies, obstacles
    global game_state, score
    global player_anim_start, player_anim_end
    global animation_start
    global shot_end, shot_start

    # 生成全部网格坐标
    cells = [
        (row, col)
        for row in range(ROWS)
        for col in range(COLS)
    ]

    # 随机生成玩家位置
    player_pos = random.choice(cells)
    cells.remove(player_pos)

    player = Player(*player_pos)

    # 固定生成6个敌人
    enemy_count = 6

    # 障碍物数量随机为1~10
    obstacle_count = random.randint(1, 10)

    # 从剩余格子中随机抽取位置
    # random.sample不会重复抽取
    selected = random.sample(
        cells,
        enemy_count + obstacle_count
    )

    # 创建敌人
    enemies = [
        Enemy(row, col)
        for row, col in selected[:enemy_count]
    ]

    # 创建障碍物集合
    obstacles = set(selected[enemy_count:])

    # 初始化分数
    score = 0

    # 游戏状态
    game_state = "playing"

    # 初始化玩家动画
    player_anim_start = player_pos
    player_anim_end = player_pos

    # 初始化敌人动画
    for enemy in enemies:

        enemy.anim_start = (enemy.row, enemy.col)
        enemy.anim_end = (enemy.row, enemy.col)

    # 初始时不需要动画
    animation_start = (
        now_ms() - ANIMATION_MS
    )

    # 初始化射击特效
    shot_end = None
    shot_start = -1000


# ============================================================
# 五、坐标转换与动画
# ============================================================

def grid_to_pixel(start, end, progress):

    # 根据动画进度计算当前网格位置
    row = start[0] + (end[0] - start[0]) * progress
    col = start[1] + (end[1] - start[1]) * progress

    # 网格坐标转换为像素坐标
    # 加0.5是为了让角色位于格子中心
    x = int((col + 0.5) * CELL)
    y = int((row + 0.5) * CELL)

    return x, y


# ============================================================
# 六、射击逻辑
# ============================================================

def shoot(dr, dc):

    global shot_end, shot_start, score

    # 从玩家所在位置开始
    row = player.row + dr
    col = player.col + dc

    # 默认射击终点为玩家所在位置
    last_cell = (player.row, player.col)

    # 沿射击方向逐格检查
    while 0 <= row < ROWS and 0 <= col < COLS:

        # 遇到障碍物，子弹停止
        if (row, col) in obstacles:
            break

        last_cell = (row, col)

        # 检查当前格子是否存在敌人
        target = None

        for enemy in enemies:

            if enemy.row == row and enemy.col == col:

                target = enemy
                break

        # 如果找到敌人
        if target is not None:

            # 消灭敌人
            enemies.remove(target)

            # 得分增加1
            score += 1

            # 子弹击中第一个敌人后停止
            break

        # 继续向前检查
        row += dr
        col += dc

    # 记录射击特效
    shot_end = last_cell
    shot_start = now_ms()


# ============================================================
# 七、敌人行动
# ============================================================

def enemy_turn():

    global game_state

    # 每个敌人依次行动
    for enemy in enemies:

        # 记录移动前的位置
        enemy.anim_start = (enemy.row, enemy.col)

        # 获取其他敌人的位置
        occupied = {
            (other.row, other.col)
            for other in enemies
            if other is not enemy
        }

        # 执行敌人AI
        enemy.move_towards(
            player,
            obstacles,
            occupied
        )

        # 记录移动后的位置
        enemy.anim_end = (enemy.row, enemy.col)

        # 判断敌人是否碰到玩家
        if (enemy.row == player.row and
                enemy.col == player.col):

            game_state = "dead"
            break


# ============================================================
# 八、玩家行动
# ============================================================

def perform_action(action, dr, dc):

    global game_state
    global player_anim_start, player_anim_end
    global animation_start

    # --------------------------------------------------------
    # 检查玩家移动是否合法
    # --------------------------------------------------------

    if action == "move":

        new_row = player.row + dr
        new_col = player.col + dc

        # 不能超出地图
        if not (0 <= new_row < ROWS and
                0 <= new_col < COLS):
            return

        # 不能穿过障碍物
        if (new_row, new_col) in obstacles:
            return

    # --------------------------------------------------------
    # 记录角色动画起点
    # --------------------------------------------------------

    player_anim_start = (player.row, player.col)
    player_anim_end = player_anim_start

    for enemy in enemies:

        enemy.anim_start = (enemy.row, enemy.col)
        enemy.anim_end = (enemy.row, enemy.col)

    # 更新玩家朝向
    player.facing = (dr, dc)

    # --------------------------------------------------------
    # 玩家移动
    # --------------------------------------------------------

    if action == "move":

        player.row = new_row
        player.col = new_col

        player_anim_end = (new_row, new_col)

        # 检查是否进入敌人所在位置
        for enemy in enemies:

            if (enemy.row == player.row and
                    enemy.col == player.col):

                game_state = "dead"
                break

    # --------------------------------------------------------
    # 玩家射击
    # --------------------------------------------------------

    elif action == "shoot":

        shoot(dr, dc)

    # --------------------------------------------------------
    # 敌人行动
    # --------------------------------------------------------

    # 只有游戏仍在进行，敌人才行动
    if game_state == "playing":

        enemy_turn()

    # --------------------------------------------------------
    # 胜利判定
    # --------------------------------------------------------

    if len(enemies) == 0 and game_state == "playing":

        game_state = "cleared"

    # 开始动画
    animation_start = now_ms()


# ============================================================
# 九、绘制网格
# ============================================================

def draw_grid():

    # 横向网格线
    for row in range(ROWS + 1):

        pygame.draw.line(
            screen,
            GRID_COLOR,
            (0, row * CELL),
            (WIDTH, row * CELL)
        )

    # 纵向网格线
    for col in range(COLS + 1):

        pygame.draw.line(
            screen,
            GRID_COLOR,
            (col * CELL, 0),
            (col * CELL, HEIGHT)
        )


# ============================================================
# 十、绘制障碍物
# ============================================================

def draw_obstacles():

    for row, col in obstacles:

        pygame.draw.rect(
            screen,
            OBSTACLE_COLOR,
            (
                col * CELL + 3,
                row * CELL + 3,
                CELL - 6,
                CELL - 6
            ),
            border_radius=5
        )


# ============================================================
# 十一、绘制射击特效
# ============================================================

def draw_shot(now):

    # 没有射击记录，不绘制
    if shot_end is None:
        return

    # 射击特效超过持续时间后消失
    if now - shot_start > SHOT_MS:
        return

    # 射击起点：玩家中心
    start = (
        int((player.col + 0.5) * CELL),
        int((player.row + 0.5) * CELL)
    )

    # 射击终点
    end = (
        int((shot_end[1] + 0.5) * CELL),
        int((shot_end[0] + 0.5) * CELL)
    )

    pygame.draw.line(
        screen,
        SHOT_COLOR,
        start,
        end,
        5
    )


# ============================================================
# 十二、绘制得分信息
# ============================================================

def draw_hud():

    # 创建半透明背景
    panel = pygame.Surface(
        (190, 55),
        pygame.SRCALPHA
    )

    panel.fill((0, 0, 0, 170))

    screen.blit(panel, (5, 5))

    # 显示分数
    score_text = small_font.render(
        f"Score: {score}",
        True,
        (255, 220, 60)
    )

    screen.blit(score_text, (15, 12))

    # 显示剩余敌人数
    enemy_text = small_font.render(
        f"Enemies: {len(enemies)}",
        True,
        (255, 255, 255)
    )

    screen.blit(enemy_text, (15, 34))


# ============================================================
# 十三、初始化游戏
# ============================================================

# ============================================================
# 训练接口（无窗口）
# ============================================================

def reset():
    """开始新一局。"""
    reset_game()


def get_state():
    """返回独立的原始状态快照；由你自己转换成 NumPy 数组。"""
    return {
        "player": (player.row, player.col),
        "enemies": [(e.row, e.col) for e in enemies],
        "obstacles": set(obstacles),
        "facing": player.facing,
        "score": score,
        "status": game_state,
    }


def get_actions():
    """返回可执行的行动；移动到敌人所在格仍合法，但会死亡。"""
    if game_state != "playing":
        return []
    actions = []
    for dr, dc in DIRECTIONS:
        r, c = player.row + dr, player.col + dc
        if 0 <= r < ROWS and 0 <= c < COLS and (r, c) not in obstacles:
            actions.append(("move", dr, dc))
        actions.append(("shoot", dr, dc))
    return actions


def step(action):
    """执行一个合法行动，返回 (本步消灭敌人数, 是否结束)。"""
    if game_state != "playing":
        raise RuntimeError("游戏已结束，请先调用 reset()")
    if action not in get_actions():
        raise ValueError(f"非法行动: {action}")
    old_score = score
    perform_action(*action)
    return score - old_score, game_state != "playing"


def play():
    """打开原版窗口，进行人工游玩。"""
    global pygame, screen, clock, font, small_font
    import pygame
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Grid Game")

    clock = pygame.time.Clock()

    font = pygame.font.SysFont(None, 48)
    small_font = pygame.font.SysFont(None, 28)

    reset_game()

    running = True


    # ============================================================
    # 十四、游戏主循环
    # ============================================================

    while running:

        now = now_ms()

        # 计算动画进度
        progress = min(
            1,
            (now - animation_start) / ANIMATION_MS
        )

        # --------------------------------------------------------
        # 1. 处理事件
        # --------------------------------------------------------

        for event in pygame.event.get():

            if event.type == pygame.QUIT:

                running = False

            if event.type == pygame.KEYDOWN:

                # ESC退出游戏
                if event.key == pygame.K_ESCAPE:

                    running = False

                # 游戏结束后按R重新开始
                elif game_state != "playing":

                    if event.key == pygame.K_r:

                        reset_game()

                # 动画结束后才能进行下一次行动
                elif now_ms() - animation_start >= ANIMATION_MS:

                    # --------------------------------------------
                    # 玩家移动：方向键
                    # --------------------------------------------

                    if event.key == pygame.K_UP:

                        perform_action("move", -1, 0)

                    elif event.key == pygame.K_DOWN:

                        perform_action("move", 1, 0)

                    elif event.key == pygame.K_LEFT:

                        perform_action("move", 0, -1)

                    elif event.key == pygame.K_RIGHT:

                        perform_action("move", 0, 1)

                    # --------------------------------------------
                    # 玩家射击：WASD
                    # --------------------------------------------

                    elif event.key == pygame.K_w:

                        perform_action("shoot", -1, 0)

                    elif event.key == pygame.K_s:

                        perform_action("shoot", 1, 0)

                    elif event.key == pygame.K_a:

                        perform_action("shoot", 0, -1)

                    elif event.key == pygame.K_d:

                        perform_action("shoot", 0, 1)

        # --------------------------------------------------------
        # 2. 更新动画进度
        # --------------------------------------------------------

        now = now_ms()

        progress = min(
            1,
            (now - animation_start) / ANIMATION_MS
        )

        # --------------------------------------------------------
        # 3. 清空画面
        # --------------------------------------------------------

        screen.fill(BG_COLOR)

        # --------------------------------------------------------
        # 4. 绘制地图
        # --------------------------------------------------------

        draw_grid()
        draw_obstacles()

        # --------------------------------------------------------
        # 5. 绘制射击特效
        # --------------------------------------------------------

        draw_shot(now)

        # --------------------------------------------------------
        # 6. 绘制敌人
        # --------------------------------------------------------

        for enemy in enemies:

            x, y = grid_to_pixel(
                enemy.anim_start,
                enemy.anim_end,
                progress
            )

            enemy.draw(screen, x, y)

        # --------------------------------------------------------
        # 7. 绘制玩家
        # --------------------------------------------------------

        x, y = grid_to_pixel(
            player_anim_start,
            player_anim_end,
            progress
        )

        player.draw(screen, x, y)

        # --------------------------------------------------------
        # 8. 绘制得分信息
        # --------------------------------------------------------

        draw_hud()

        # --------------------------------------------------------
        # 9. 游戏结束画面
        # --------------------------------------------------------

        if game_state != "playing":

            # 半透明遮罩
            overlay = pygame.Surface(
                (WIDTH, HEIGHT),
                pygame.SRCALPHA
            )

            overlay.fill((0, 0, 0, 180))

            screen.blit(overlay, (0, 0))

            # 根据游戏状态显示结果
            if game_state == "cleared":

                message = "ALL CLEAR!"

            else:

                message = "GAME OVER"

            # 显示游戏结果
            text = font.render(
                message,
                True,
                (255, 255, 255)
            )

            text_rect = text.get_rect(
                center=(WIDTH // 2, HEIGHT // 2 - 45)
            )

            screen.blit(text, text_rect)

            # 显示最终得分
            score_text = font.render(
                f"Score: {score}",
                True,
                (255, 220, 60)
            )

            score_rect = score_text.get_rect(
                center=(WIDTH // 2, HEIGHT // 2 + 10)
            )

            screen.blit(score_text, score_rect)

            # 重新开始提示
            restart_text = small_font.render(
                "Press R to Restart",
                True,
                (220, 220, 220)
            )

            restart_rect = restart_text.get_rect(
                center=(WIDTH // 2, HEIGHT // 2 + 75)
            )

            screen.blit(restart_text, restart_rect)

        # --------------------------------------------------------
        # 10. 更新窗口标题
        # --------------------------------------------------------

        pygame.display.set_caption(
            f"Grid Game | Score: {score}/6 | Enemies: {len(enemies)}"
        )

        # --------------------------------------------------------
        # 11. 更新屏幕
        # --------------------------------------------------------

        pygame.display.flip()

        # --------------------------------------------------------
        # 12. 限制帧率
        # --------------------------------------------------------

        clock.tick(FPS)


    # ============================================================
    # 十五、退出游戏
    # ============================================================

    pygame.quit()


if __name__ == "__main__":
    play()
