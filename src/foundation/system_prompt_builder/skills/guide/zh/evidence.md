# 数字和想法从哪里来

## 比赛数据研究

| 这里用到的结论 | 来源 |
|---|---|
| 进攻时的保护：平均 3.7 名防守者对 2.0 名进攻者，距本方球门 44 米，横向 28 米；人更多、更紧凑、更快夺回球权的球队更成功 | Forcher 等，2023，153 场德甲比赛，[JSSM / PMC10690503](https://pmc.ncbi.nlm.nih.gov/articles/PMC10690503/) |
| 离球最近的五名防守者是否紧凑很重要，全队是否紧凑几乎没有影响 | Forcher 等，同一赛季，[摘要](https://cir.nii.ac.jp/crid/1360861403644016128?lang=en) |
| 丢球后 5 秒内夺回：10 米内人数占优时 36.2%，人数较少时 30.2%；约 27% 的丢球会立刻反抢 | Bauer 和 Anzer，2021，六个德甲赛季，[DMKD](https://link.springer.com/article/10.1007/s10618-021-00763-7) |
| 有 4-5 人参与的反击，形成射门的几率约为 1-3 人时的 2.9 倍；5 秒内的反击有 71% 以射门结束；73% 的射门在禁区内 | Armatas 等，2022，185 次欧冠反击，[PDF](https://wbc.poznan.pl//Content/522977/1_Armatas_TSS_2022_294_141-150.pdf) |
| 直塞和倒三角之后的射门进球率超过 25%，普通传球之后 5%，个人突破之后 10.5% | American Soccer Analysis，[Where goals come from](https://americansocceranalysis.com/home/2021/2/25/where-goals-come-from-the-five-progressive-passes) |
| 低平的倒三角、推传和平快球横扫门前：24% 的射门进球，全部射门是 10% | FIFA，[2024 年 U-17 女足世界杯](https://www.fifatrainingcentre.com/en/game/tournaments/fu17wwcfu17wwc-24/2024/high-value-chance-creation-from-low-cut-back-push-and-driven-crosses-passes.php) |
| 2018 年世界杯 949 次运动战传中，2.1% 带来进球 | Mitrotasios 等，2022，[PDF](https://vuir.vu.edu.au/46384/1/MJSSM_March_2022_Mitrotasios.pdf) |
| 传中到来时，禁区里平均三名进攻者对四名防守者 | UEFA，[女足欧冠分析](https://www.uefa.com/womenschampionsleague/news/027f-17960e899457-ba4c2d00eba0-1000--uefa-women-s-champions-league-performance-insight-how-cros) |
| 防线相对于球的高度，最能区分成功和失败的防守 | 2025 年对巴塞罗那和皇家马德里的研究，[arXiv 2511.06191](https://arxiv.org/html/2511.06191v1) |
| 无球球员把对手带走，给队友创造空间 | Fernandez 和 Bornn，2018，“Wide Open Spaces”，[概要](https://grootai.github.io/A-Statistical-Technique-for-Measuring-Space-Creation-in-Professional-Soccer) |
| 用到达概率、收益和风险给传球打分 | 关于期望控球价值的研究，例如 [arXiv 2502.02565](https://arxiv.org/html/2502.02565v1) |
| 越过对方一条线的传球能推进区域、进入进攻三区 | [arXiv 2603.28916](https://arxiv.org/html/2603.28916v1) |

## 教练文章

- 阵型及其优缺点：[Coaches' Voice](https://learning.coachesvoice.com/cv/formations-football-tactics-explained-best-most-used/)
- 位置打法、通道与错位站位：[Spielverlagerung](https://spielverlagerung.com/2014/12/25/juego-de-posicion-under-pep-guardiola/)
- 高位逼抢与逼抢信号：[Coaches' Voice](https://learning.coachesvoice.com/cv/in-focus-high-press/)；中位防守：[Coaches' Voice](https://learning.coachesvoice.com/cv/mid-block-football-tactics-explained/)
- 进攻时的保护：[Coaches' Voice](https://learning.coachesvoice.com/?p=71763)、[Spielverlagerung](https://spielverlagerung.com/2021/07/05/tactical-theory-the-various-forms-of-rest-defence/)
- 自由人：[Coaches' Voice](https://learning.coachesvoice.com/?p=48272)；伪九号：[FourFourTwo](https://www.fourfourtwo.com/features/false-nine-football-tactics-explained)
- 角色概览：[Guide to Football](https://guidetofootball.pages.dev/tactics/roles/)
- 各位置的传球：15 支英超球队的 21,000 次传球，2019/20 赛季，[IJEMS](https://ojs.lib.unideb.hu/IJEMS/article/download/10784/9703/21851)

## 足球经理

球队设置表，以及有球角色和无球角色的划分，参考了这个系列游戏的思路：[FM26 球队指令](https://www.fmscout.com/a-fm26-team-instructions-guide.html)、[FM26 角色](https://realsport101.com/article/the-ultimate-guide-to-all-football-manager-26-player-roles)。代码里的数字是我们自己的。

## 在 Agent Pitch 里测得

传球和射门成功率：66 场模拟比赛，23 支球队，2026 年 12 月，3D 物理。
