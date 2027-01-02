# 描述战术

[English](tactics.md) | 简体中文

球队不需要写程序。它继承**基础战术**，也就是一套完整的踢法，只需要描述不同的地方：全队的设置、每名球员的角色，以及比赛中的变化。足球经理类游戏也是这样做的。

```yaml
# strategies/red_lions.yaml
name: Red Lions
style: high_press                       # 高位逼抢
formation: 4-3-3

team:
  mentality: attacking                  # 心态：进攻
  passing: shorter                      # 传球方式：偏短
  defensive_line: higher                # 防线位置：偏高

players:
  full_backs: {crossing: more}          # 一组球员：边后卫多传中
  DM: {role: anchor}                    # 单后腰
  LCM: {role: box_to_box, look_for: [ST, LW]}
  LW: {role: inside_forward, shooting: more}
  ST: {role: false_nine}                # 伪九号
  RCB: {mark: striker}                  # 盯防对方射门最好的前锋

playmakers: [DM, LCM]                   # 围绕他们组织进攻

changes:                                # 第 75 分钟起如果落后
  - when: {from_minute: 75, score: losing}
    team: {mentality: very_attacking, passing: more_direct}
```

文件里的单词是固定的编号，在任何语言的界面里都一样，所以一套战术到哪里都能用。界面和本页的表格会写出它们的中文意思。

**设计 → 战术 → 新建战术 → 用设置描述** 会打开表单：先选阵型和风格，再修改全队的设置，或者点一名球员单独设置。**文本** 标签显示同样内容的文字形式，两边都可以改。你选中的选项是实心的，下面带横线的来自风格、角色或基础战术。再点一次选中的选项，就回到原来的值。

![中文界面里的战术表单：左边是球队，右边是球员的设置](imgs/strategy/tactic-form-zh.png)

也可以把文件直接放进数据文件夹的 `strategies/`。之后它和其他战术一样：球队可以使用它，参加单场比赛、系列赛、杯赛和联赛，也可以放进[战术包](packs.md)。

大模型可以替你写描述：选择 **让模型写**，“模型写成”选 **设置（不用代码）**。它会拿到下面的全部设置、你提到的指南页面，选了球队时还有全队名单。写错的词会连同更正一起退回给它。提示词大约只有生成程序时的三分之一，结果可以在表单里继续修改。

## 谁继承谁

基础战术 → `style` 风格 → `team` 球队 → `role` 角色 → 球员自己的设置。后面的优先于前面的，没有提到的保持原样。基础战术变得更好，每支用描述式战术的球队都会跟着变好。

需要知道三个词：

- **默认。** 每项设置都有一个表示“没有特别要求”的选项。它在下面的表格里是**粗体**，不需要写。
- **心态**会小幅带动好几项设置。你自己设置的优先。
- **球员设置是相对的。** 某名球员的 `passing: shorter` 表示比全队传得更短。

| 条目 | 含义 |
|---|---|
| `name`、`description` | 给人看的名称和说明 |
| `style` | 作为起点的一组球队设置 |
| `formation` | 谁站在哪里；它的位置名称在下面各处使用。没有写时，由名单里的位置决定 |
| `formation_with_ball` | 进攻时的站位，如果和平时不同，例如 `3-2-5` |
| `formation_without_ball` | 防守时的站位，如果和平时不同，例如 `4-4-2`。`4-3-3` 没有写时按 `4-4-2` 防守 |
| `team` | [球队设置](#球队设置) |
| `players` | [球员设置](#球员设置)，按位置（`LW`）或一组人（`defenders` 后卫、`centre_backs` 中后卫、`full_backs` 边后卫、`midfielders` 中场、`wingers` 边锋、`forwards` 前锋、`strikers` 中锋、`goalkeeper` 门将） |
| `playmakers` | 组织进攻时其他人优先找的位置，第一个最优先 |
| `takers` | 谁主罚 `corners` 角球、对方门前的 `free_kicks` 任意球、`penalties` 点球，以及长距离掷入禁区的 `throw_ins` 界外球：一个位置，或按优先顺序写几个。不写时由附近最合适的人主罚 |
| `changes` | 最多六段，描述比赛某一阶段的变化 |
| `tune` | 用数值代替单词，做精细调整 |
| `code` | 替换个别决定的函数 |

球员条目还可以有：

- `role`：一组有名称的球员设置；他自己的设置优先。没有写时，他按该位置的常规角色踢，例如中锋是前插型前锋，后腰是拖后组织核心；这个常规角色的优先级低于风格和球队设置
- `look_for`：他喜欢传给哪些位置，例如 `[ST, LW]`
- `mark`：他专门盯防的一名对手：球衣号码、`playmaker`（传球最好的中场）、`striker`（射门最好的前锋）或 `dribbler`（盘带最好的球员）
- `with_ball`、`without_ball`：他在另一个阵型里的位置，见下文
- `note`：写给人看的一句话：他为什么这样踢
- `tune`：只对他有效的数值

名单里的球员按阵型的顺序就位：门将、后卫、中场、前锋，每条线从左到右。所以 4-3-3 的名单要有四名后卫、三名中场和三名前锋。

## 有球一种站位，无球另一种

真实的球队防守和进攻往往是两种阵型。写出它们的名称，每个人就去最近的位置。最近的位置不合适时，就明确写出来：

```yaml
formation: 4-2-3-1
formation_with_ball: 3-2-5
formation_without_ball: 4-4-2
players:
  LB: {role: inverted_full_back, with_ball: LDM, note: "进攻时站到后腰旁边"}
  RB: {with_ball: RCB}
  RDM: {with_ball: RAM}
```

角色属于他在 `formation` 里的位置，另外两种站位只改变他站在哪里。站位变化太大要付出代价，因为球权经常易手。

## 比赛中的变化

`when` 可以写 `from_minute` 从第几分钟、`to_minute` 到第几分钟（按 90 分钟计，与模拟时长无关）和 `score` 比分：`losing` 落后、`losing_by_two` 落后两球以上、`drawing` 平局、`winning` 领先、`winning_by_two` 领先两球以上、`not_winning` 没有领先、`not_losing` 没有落后。每段只写与其余描述不同的地方。写上 `formation_with_ball` 或 `formation_without_ball` 还能换阵型，比如领先时用 `5-4-1` 守住，落后时用 `3-2-5` 压上；谁在新阵型里站哪儿，在这一段的 `players` 里重新写。几段同时成立时，列表里最后一段优先。

## 自己的代码

设置表达不了的，写进 `code`：用下面这些名称定义 Python 函数。每个函数都能拿到基础战术对当前局面的全部了解，返回一个[动作](strategies.md)，或者返回 `None`，把决定留给基础战术。这样你只写一个想法，不用写整套战术。

```yaml
formation: 4-4-2
code: |
  def corner(g):
      # 附近有队友空出来时，主罚者开短角球
      if g["taker"] != g["id"] or not g["ready"]:
          return None
      near = [p for q, p in g["mates"] if g["distance"](p["position"], g["position"]) < 12 and g["free"](p["position"]) > 4]
      return Pass(target_pos=near[0]["position"], power=9) if near else None
```

| 函数 | 什么时候调用 |
|---|---|
| `position` | 总会调用，决定他的站位：返回 `(x, y)` 或 `None` |
| `on_ball` | 运动战中他持球 |
| `support` | 队友持球 |
| `defend` | 对手持球 |
| `loose_ball` | 没有人控球 |
| `corner` | 开角球之前，不论是本方还是对方的 |
| `restart` | 其他重新开球之前 |
| `goalkeeper` | 门将，总会调用 |

`g` 包含：

| 信息 | |
|---|---|
| `me`、`id`、`position`、`line`、`side` | 球员自己：状态、编号、场上位置、所在的线（`CB`、`WG` 等）和左右（+ 为左） |
| `home` | 基础战术希望他站的位置 |
| `players`、`mates`、`opponents` | 所有人；`mates` 是 `(id, player)` 的列表 |
| `ball`、`ball_at`、`carrier`、`path` | 球在哪里、推进到多远（0 到 1）、谁在控球、无主球会到哪里 |
| `we_attack`、`taker`、`ready`、`offside_line` | 是否本方进攻、谁主罚、能不能开球、最后一名后卫（0 到 1） |
| `tactic` | 他的设置，换算成数值 |
| `memory` | 在多次调用之间保留的字典 |
| `game` | 完整的[比赛状态](strategies.md) |

| 辅助函数 | |
|---|---|
| `at(forward, y)` | 按推进深度给出一个地点 |
| `forward(spot)`、`distance(a, b)`、`free(spot)`、`lane(a, b)`、`xg(spot)` | 测量 |
| `go(spot, speed)`、`walk(spot)`、`meet()` | 动作：跑过去、站好位置、去拿无主球 |
| `options()`、`play(option)`、`shot()`、`clear()` | 他看到的传球选择，最好的在前；传出其中一个；射门；最好的解围，形式是 `(score, action)` |

代码要求的跑动和其他跑动一样执行：只是移动位置时，他会保持这段跑动片刻，发力也平缓。需要他立刻出发时，速度要给到 0.8 以上。

代码和其他[战术代码](strategies.md)在同样的沙箱里运行。

## 设置真的有用吗

每项设置都有测得到的效果：`python tools/tactic_check.py` 让两支相同的球队用相反的设置互相比赛，测量设置承诺的效果。没有兑现承诺的设置会被删掉。

## 全部设置

编号后面是界面上的名称，**粗体**是默认选项。

<!-- written by tools/tactic_docs.py from src/tactic -->

### 球队设置

**总体**

| 设置 | 选项 | 作用 |
|---|---|---|
| `mentality` 心态 | very_defensive 极度防守、defensive 防守、**balanced 均衡**、attacking 进攻、very_attacking 极度进攻 | 球队为了进球愿意冒多大风险。它会小幅带动许多其他设置，但你自己选的设置优先。 |
| `tempo` 节奏 | slow 慢、**normal 正常**、fast 快 | 球员身边有空间时，拿球多久才出球。 |
| `width` 进攻宽度 | narrow 收窄、**normal 正常**、wide 拉开 | 有球时全队拉开多宽。 |
| `men_forward` 压上人数 | few 少、**normal 正常**、many 多 | 多少人参与进攻，其余的人留在球的后方。 |

**传球**

| 设置 | 选项 | 作用 |
|---|---|---|
| `passing` 传球方式 | much_shorter 极短、shorter 偏短、**mixed 混合**、more_direct 偏直接、much_more_direct 非常直接 | 稳妥的短传脚下球，还是尽早往前送。 |
| `possession` 控球意愿 | take_risks 敢于冒险、**normal 正常**、keep_it 控住球 | 没有好机会时，球队有多看重球权。 |
| `through_balls` 直塞球 | rarely 少用、**normal 正常**、often 多用 | 打对方最后一名后卫身后的传球。 |
| `attack_down` 进攻方向 | left 左路、**both_sides 两侧**、right 右路、wings 边路、middle 中路 | 主要从哪里进攻。 |
| `overload` 吸引到一侧再转移 | left 聚在左路、**none 不刻意**、right 聚在右路 | 多人聚在一侧打短传，等对方都被吸引过来，再长传转移给远端边路无人盯防的队友。 |

**进攻三区**

| 设置 | 选项 | 作用 |
|---|---|---|
| `runs_in_behind` 前插身后 | rarely 少、**normal 正常**、often 多 | 前锋多久插一次对方防线身后。 |
| `crossing` 传中 | rarely 少、**normal 正常**、often 多、early 提前传中 | 从边路传中；提前传中不等下到底线。 |
| `dribbling` 盘带 | less 少、**normal 正常**、more 多 | 球员多愿意带球过人。 |
| `shooting` 门前耐心 | work_it_in 做进禁区、**normal 正常**、shoot_early 早打门 | 把球做进禁区再打，还是有机会就射。 |
| `long_shots` 远射 | rarely 少、**normal 正常**、often 多 | 禁区外的射门。 |
| `full_backs` 边后卫 | stay_back 留守、**normal 正常**、overlap 套边插上 | 边后卫留守、跟进还是套边。 |

**无球时**

| 设置 | 选项 | 作用 |
|---|---|---|
| `defensive_line` 防线位置 | much_deeper 极深、deeper 偏深、**normal 正常**、higher 偏高、much_higher 极高 | 后防线离本方球门多远。 |
| `pressing` 逼抢起点 | own_box 本方禁区、own_half 本方半场、**midfield 中场**、their_half 对方半场、everywhere 全场 | 球到什么位置开始上抢。 |
| `pressers` 逼抢强度 | one 一人、**two 两人**、three 三人 | 几个人去逼持球人。 |
| `marking` 盯防方式 | **zonal 区域**、mixed 混合、man_to_man 人盯人 | 区域：各守一片，谁进来盯谁。人盯人：各自跟住自己的对手。 |
| `tightness` 盯人松紧 | loose 放松、**normal 正常**、tight 贴身 | 防守人离对手多近，多远就开始盯。 |
| `tackling` 抢断力度 | stay_on_feet 不轻易下脚、**normal 正常**、hard 凶狠 | 不轻易下脚，还是凶狠上抢：抢下更多球，犯规也更多。 |
| `block_width` 防守宽度 | narrow 收窄、**normal 正常**、wide 拉开 | 收窄封中路，拉开封边路。 |
| `between_the_lines` 三线距离 | close 紧凑、**normal 正常**、apart 拉开 | 后卫、中场、前锋三条线保持多近。紧凑：线与线之间没有空当；拉开：前锋留在前面等反击。 |

**攻守转换**

| 设置 | 选项 | 作用 |
|---|---|---|
| `after_losing_the_ball` 丢球之后 | regroup 回撤落位、**normal 正常**、counter_press 就地反抢 | 立刻反抢，还是先回撤落位。 |
| `after_winning_the_ball` 夺回球权后 | keep_it 先控住、**normal 正常**、counter 快速反击 | 趁对方没落位向前打，还是先控住球再组织。 |

**替补席**

| 设置 | 选项 | 作用 |
|---|---|---|
| `substitutions` 换人时机 | early 提前、**normal 正常**、late 推迟、only_when_hurt 只换伤员 | 什么时候换人：60 分钟后换两个，70 分钟后再换两个，临近结束换一个，体力耗尽的随时换下。可以整体提前或推迟 15 分钟，也可以只换受伤的人。 |

**定位球**

| 设置 | 选项 | 作用 |
|---|---|---|
| `corners` 角球落点 | **mixed 变化**、near_post 前点、middle 中路、far_post 后点、penalty_spot 点球点、short 短角球 | 角球开到哪里。 |
| `corner_defence` 防守角球 | **mixed 混合**、man_to_man 人盯人、zonal 区域 | 混合：三人守球门区，其他人每人盯一个；也可以几乎全部盯人，或者全部守区域。 |
| `throw_ins` 对方门前的界外球 | **normal 正常**、long 长距离掷入禁区 | 掷给无人盯防的队友，或像角球一样长距离掷入禁区，高个子都到门前。 |

### 球员设置

**跑位**

| 设置 | 选项 | 作用 |
|---|---|---|
| `forward_runs` 插上 | hold_position 守住位置、**normal 正常**、get_forward 积极插上 | 参与进攻，还是在后面守住位置。 |
| `runs_in_behind` 插身后 | never 从不、**normal 正常**、often 经常 | 跑到最后一名后卫身后。中场和边后卫只有在这里要求时才会这样跑。 |
| `position` 活动自由 | stay 守位、**normal 正常**、roam 自由跑动 | 待在阵型给他的位置，还是到处找球。 |
| `width` 站位宽度 | narrow 靠里、**normal 正常**、wide 贴边 | 站得靠里，还是贴着边线。 |
| `build_up` 组织进攻时 | **normal 正常**、drop_between 回撤到中卫之间 | 两名以上对手逼抢中卫时，这名中场回撤到两名中卫之间：中卫向两侧拉开，边后卫压上。 |
| `support_run` 超越边锋 | **overlap 外侧套边**、underlap 内侧插上 | 边后卫从持球人身边前插：从外侧沿边线套上，或从内侧插进对方中卫旁的空当。 |

**有球时**

| 设置 | 选项 | 作用 |
|---|---|---|
| `dribbling` 盘带 | less 少、**normal 正常**、more 多 | 过人还是传球。 |
| `run_with_ball` 带球方向 | outside 走外线、**normal 正常**、inside 内切 | 边路球员内切还是走外线。 |
| `on_the_ball` 拿球时间 | play_quickly 快速出球、**normal 正常**、hold_it_up 拿球等人 | 马上出球，还是护住球等队友上来。 |
| `shooting` 射门 | less 少射、**normal 正常**、more 多射 | 多好的机会才射门。 |

**传球**

| 设置 | 选项 | 作用 |
|---|---|---|
| `passing` 传球 | shorter 更短、**normal 正常**、more_direct 更直接 | 比全队传得更短或更直接。 |
| `risk` 冒险程度 | safe 稳妥、**normal 正常**、risky 冒险 | 只传稳妥的球，还是敢传撕开防线的球。 |
| `direction` 出球方向 | inside 中路、left 左侧、**normal 正常**、right 右侧、outside 边路 | 先往哪边看。 |
| `crossing` 传中 | less 少、**normal 正常**、more 多、early 提前传中 | 在边路拿球时传中。 |

**无球时**

| 设置 | 选项 | 作用 |
|---|---|---|
| `pressing` 逼抢 | less 少、**normal 正常**、more 多 | 比全队更早或更晚去逼抢。 |
| `marking` 盯防 | zonal 区域、**normal 正常**、tight 贴身 | 守住区域，还是贴住一个人。 |
| `tackling` 抢断 | stay_on_feet 不轻易下脚、**normal 正常**、hard 凶狠 | 不轻易下脚，还是凶狠上抢。 |

**门将**

| 设置 | 选项 | 作用 |
|---|---|---|
| `sweeping` 出击 | stay_on_line 守门线、**normal 正常**、sweep 积极出击 | 守在门线，还是站高一些，清理防线身后的球。只适用于门将。 |
| `distribution` 门将出球 | short 短传、**normal 正常**、long 大脚 | 短传给后卫，还是大脚找前锋（如果选了他找谁，就优先找他们）。只适用于门将。 |

### 风格

| 风格 | 球队设置 |
|---|---|
| `balanced` 均衡 | 无 |
| `positional_possession` 传控 | passing: shorter, possession: keep_it, tempo: slow, width: wide, defensive_line: higher, pressing: their_half, after_losing_the_ball: counter_press, after_winning_the_ball: keep_it, shooting: work_it_in, long_shots: rarely |
| `high_press` 高位逼抢 | tempo: fast, passing: more_direct, defensive_line: higher, pressing: everywhere, pressers: three, after_losing_the_ball: counter_press, after_winning_the_ball: counter, runs_in_behind: often, between_the_lines: close |
| `mid_block` 中位防守 | after_losing_the_ball: regroup, block_width: narrow, between_the_lines: close |
| `low_block_counter` 防守反击 | mentality: defensive, defensive_line: deeper, pressing: own_half, block_width: narrow, after_losing_the_ball: regroup, after_winning_the_ball: counter, runs_in_behind: often, passing: more_direct |
| `direct_play` 长传直接打法 | passing: much_more_direct, tempo: fast, crossing: early, possession: take_risks, men_forward: many |
| `wing_play` 边路进攻 | width: wide, attack_down: wings, crossing: often, full_backs: overlap, corners: far_post |
| `catenaccio` 链式防守 | mentality: very_defensive, defensive_line: much_deeper, pressing: own_box, marking: man_to_man, tightness: tight, tackling: hard, after_losing_the_ball: regroup, after_winning_the_ball: counter |
| `relational_play` 自由换位 | width: narrow, attack_down: middle, passing: shorter, tempo: fast, dribbling: more, through_balls: often |

### 角色

| 角色 | 能踢的位置 | 球员设置 |
|---|---|---|
| `goalkeeper` 门将 | GK | 无 |
| `sweeper_keeper` 出击型门将 | GK | sweeping: sweep, distribution: short |
| `line_keeper` 门线型门将 | GK | sweeping: stay_on_line, distribution: long |
| `centre_back` 中后卫 | CB | 无 |
| `stopper` 上抢型中卫 | CB | marking: tight, pressing: more, passing: shorter |
| `covering_centre_back` 拖后型中卫 | CB | pressing: less, forward_runs: hold_position, tackling: stay_on_feet |
| `man_marker` 盯人中卫 | CB, FB, WB, DM, CM | marking: tight, forward_runs: hold_position, risk: safe |
| `ball_playing_centre_back` 出球中卫 | CB | risk: risky, passing: more_direct, dribbling: more |
| `libero` 自由人 | CB | forward_runs: get_forward, risk: risky, pressing: less, dribbling: more |
| `wide_centre_back` 边中卫 | CB | forward_runs: get_forward, width: wide |
| `full_back` 边后卫 | FB, WB | 无 |
| `defensive_full_back` 防守型边后卫 | FB, WB | forward_runs: hold_position, crossing: less, dribbling: less |
| `attacking_full_back` 助攻型边后卫 | FB, WB | forward_runs: get_forward, width: wide, crossing: more |
| `underlapping_full_back` 内插型边后卫 | FB, WB | forward_runs: get_forward, support_run: underlap |
| `inverted_full_back` 内收型边后卫 | FB, WB | width: narrow, crossing: less, direction: inside |
| `wing_back` 翼卫 | FB, WB | forward_runs: get_forward, width: wide, crossing: more, run_with_ball: outside |
| `anchor` 单后腰 | DM, CM, AM | forward_runs: hold_position, position: stay, risk: safe, shooting: less |
| `ball_winner` 抢断型中场 | DM, CM, AM | pressing: more, tackling: hard, passing: shorter, risk: safe |
| `deep_lying_playmaker` 拖后组织核心 | DM, CM, AM | forward_runs: hold_position, risk: risky, on_the_ball: hold_it_up, pressing: less |
| `half_back` 后撤型后腰 | DM, CM, AM | forward_runs: hold_position, position: stay, risk: safe, pressing: less, build_up: drop_between |
| `segundo_volante` 插上型后腰 | DM, CM, AM | forward_runs: get_forward, runs_in_behind: often, shooting: more |
| `box_to_box` 全能中场 | DM, CM, AM | forward_runs: get_forward, position: roam, pressing: more |
| `mezzala` 肋部中场 | DM, CM, AM | forward_runs: get_forward, width: wide, risk: risky, dribbling: more |
| `carrilero` 穿梭型中场 | DM, CM, AM | width: wide, risk: safe, forward_runs: hold_position |
| `number_10` 前腰 | AM, WG, ST | position: roam, risk: risky, pressing: less |
| `enganche` 古典前腰 | AM, WG, ST | position: stay, on_the_ball: hold_it_up, risk: risky, pressing: less |
| `trequartista` 自由前腰 | AM, WG, ST | position: roam, dribbling: more, risk: risky, pressing: less |
| `shadow_striker` 影锋 | AM, WG, ST | forward_runs: get_forward, runs_in_behind: often, shooting: more |
| `winger` 边锋 | WG, WM, AM, WB | width: wide, run_with_ball: outside, dribbling: more, crossing: more |
| `inside_forward` 内切边锋 | WG, WM, AM, WB | run_with_ball: inside, dribbling: more, shooting: more, runs_in_behind: often, crossing: less |
| `raumdeuter` 空间阅读者 | WG, WM, AM, WB | position: roam, runs_in_behind: often, shooting: more, dribbling: less, pressing: less |
| `wide_midfielder` 边前卫 | WG, WM, AM, WB | crossing: more, pressing: more |
| `defensive_winger` 防守型边锋 | WG, WM, AM, WB | forward_runs: hold_position, pressing: more, marking: tight |
| `wide_playmaker` 边路组织者 | WG, WM, AM, WB | width: narrow, risk: risky, on_the_ball: hold_it_up, crossing: less |
| `advanced_forward` 突前前锋 | AM, WG, ST | runs_in_behind: often, dribbling: more, shooting: more |
| `poacher` 抢点前锋 | AM, WG, ST | runs_in_behind: often, position: stay, dribbling: less, shooting: more, on_the_ball: play_quickly |
| `target_man` 支点中锋 | AM, WG, ST | on_the_ball: hold_it_up, runs_in_behind: never, dribbling: less, position: stay |
| `deep_lying_forward` 回撤型前锋 | AM, WG, ST | forward_runs: hold_position, risk: risky, on_the_ball: hold_it_up |
| `false_nine` 伪九号 | AM, WG, ST | forward_runs: hold_position, position: roam, dribbling: more, risk: risky |
| `pressing_forward` 逼抢型前锋 | AM, WG, ST | pressing: more, tackling: hard, runs_in_behind: often |
| `second_striker` 二前锋 | AM, WG, ST | position: roam, runs_in_behind: often, shooting: more |

### 阵型

| 阵型 | 位置 |
|---|---|
| `4-3-3` | GK, LB, LCB, RCB, RB, LCM, DM, RCM, LW, ST, RW |
| `4-2-3-1` | GK, LB, LCB, RCB, RB, LDM, AM, RDM, LW, ST, RW |
| `4-4-2` | GK, LB, LCB, RCB, RB, LM, LCM, RCM, RM, LS, RS |
| `4-1-4-1` | GK, LB, LCB, RCB, RB, LM, LCM, DM, RCM, RM, ST |
| `4-5-1` | GK, LB, LCB, RCB, RB, LM, LCM, DM, RCM, RM, ST |
| `4-3-1-2` | GK, LB, LCB, RCB, RB, LCM, AM, DM, RCM, LS, RS |
| `4-2-4` | GK, LB, LCB, RCB, RB, LCM, RCM, LW, LS, RS, RW |
| `3-4-3` | GK, LWB, LCB, CB, RCB, RWB, LCM, RCM, LW, ST, RW |
| `3-4-2-1` | GK, LWB, LCB, CB, RCB, RWB, LAM, LCM, RCM, RAM, ST |
| `3-5-2` | GK, LWB, LCB, CB, RCB, RWB, LCM, DM, RCM, LS, RS |
| `5-3-2` | GK, LWB, LCB, CB, RCB, RWB, LCM, DM, RCM, LS, RS |
| `5-4-1` | GK, LWB, LCB, CB, RCB, RWB, LM, LCM, RCM, RM, ST |
| `3-2-5` | GK, LCB, CB, RCB, LDM, RDM, LW, LAM, ST, RAM, RW |
| `2-3-5` | GK, LCB, RCB, LDM, DM, RDM, LW, LAM, ST, RAM, RW |

### `tune` 里的数值

| 数值 | 默认 | 最小 | 最大 | 作用 |
|---|---|---|---|---|
| `press` | 0.4 | 0.0 | 1.0 | 在多靠前的位置开始抢球 |
| `line` | 0.55 | 0.0 | 1.0 | 后防线的高度 |
| `keep` | 0.9 | 0.0 | 1.8 | 球权的价值：越高越没人冒险丢球 |
| `direct` | 0.5 | 0.0 | 1.4 | 尽早向前传的价值 |
| `width` | 1.0 | 0.7 | 1.25 | 有球时拉开的宽度 |
| `overlap` | 0.55 | 0.0 | 1.0 | 边后卫压上多高、多久套边一次 |
| `cross` | 0.5 | 0.0 | 1.2 | 边路球员多愿意传中 |
| `serve` | 1.0 | 0.0 | 4.0 | 传中相对其他传球的价值 |
| `flank` | 0 | -1 | 1 | 1：进攻走边路，队友提前进禁区等传中；-1：边路球员往里带 |
| `commit` | 0.8 | 0.0 | 1.0 | 多少人参与进攻 |
| `behind` | 0.55 | 0.0 | 1.0 | 前锋多久插一次身后 |
| `mark` | 0.55 | 0.0 | 1.0 | 后卫离开位置多远去盯人 |
| `left` | 0.0 | -4.0 | 4.0 | 进攻方向：+ 偏左，- 偏右 |
| `shoot` | 0.014 | 0.004 | 0.06 | 机会要多好才射门 |
| `long` | 0.8 | 0.0 | 1.6 | 多愿意在禁区外射门 |
| `look` | 26.0 | 4.0 | 70.0 | 身边有空间的球员出球前拿球的帧数 |
| `fear` | 1.0 | 0.3 | 2.5 | 传球时丢球的代价有多重 |
| `through` | 0.0 | -0.05 | 0.12 | 打最后一名后卫身后的传球的额外价值 |
| `split` | 0 | -1 | 1 | 1：找最后一名后卫身后的传球，以及在那里启动的队友；-1：不传这种球 |
| `toward` | 0.0 | -5.0 | 5.0 | 往边路传（+）或往中路传（-） |
| `dribble` | 1.0 | 0.2 | 4.0 | 多愿意过人 |
| `inside` | 0 | -1 | 1 | 边路球员持球时：1 内切，-1 走外线 |
| `early` | 0 | 0 | 1 | 1：提前传中，不下底线 |
| `forward` | 0.0 | -0.25 | 0.25 | 进攻时站位更靠前（+）或更靠后（-） |
| `wider` | 1.0 | 0.4 | 1.4 | 进攻时比自己的位置站得更宽或更窄 |
| `roam` | 1.0 | 0.4 | 2.5 | 离开位置多远去找球 |
| `free` | 0 | -1 | 1 | 1：球在哪边就去哪边；-1：守住自己的位置 |
| `runner` | 随位置而定 | 0.0 | 0.3 | 离对方最后一条线多远就开始插身后；0：从不 |
| `lost` | 15 | -80 | 80 | 丢球后的帧数：+ 全队反抢，- 先回撤 |
| `won` | 0 | -80 | 80 | 得球后的帧数：+ 快速向前，- 先控住 |
| `hunters` | 2 | 1 | 4 | 几个人去逼持球人 |
| `tackle` | 1.0 | 0.5 | 1.5 | 多远就下脚抢断 |
| `force` | 1.0 | 0.2 | 1.5 | 抢得多凶：抢下更多球，犯规也更多 |
| `man` | 0.0 | 0.0 | 1.0 | 0 区域防守，1 人盯人 |
| `gap` | 1.6 | 0.8 | 4.0 | 盯人者离对手的距离（米） |
| `compact` | 1.0 | 0.75 | 1.3 | 无球时全队的宽度 |
| `circulate` | 0.0 | 0.0 | 1.5 | 对方站好位时，球来回倒多久，直到出现空当 |
| `between` | 1.0 | 0.75 | 1.3 | 三条线之间的距离，越小越紧凑 |
| `fresh` | 0.0 | -0.3 | 1.0 | 疲劳球员提前（-）或推迟（+）多久换下，按比赛时长的比例；1：只换伤员 |
| `sweep` | 1.0 | 0.4 | 1.6 | 门将：离门线多远，多早出击处理身后球 |
| `launch` | 0 | -1 | 1 | 门将：1 开大脚，-1 受到压迫也短传 |
| `drop` | 0 | 0 | 1 | 1：组织进攻时，如果有两人以上逼抢中卫，就回撤到两名中卫之间 |
| `lure` | 0 | -1 | 1 | 1：多人聚在左路，等对方都过来，再转移到右路；-1 则相反 |
| `under` | 0 | 0 | 1 | 边后卫：1 从边锋内侧前插，不沿边线 |
| `hurl` | 0 | 0 | 1 | 对方门前的界外球：1 直接掷向禁区，高个子都进禁区 |
| `corner_zonal` | 0.5 | 0.0 | 1.0 | 1：角球区域防守 |
