# 按实际体型绑定

## 拟合坐标

`assets/biped.json` 是伸臂 T 姿势的起点。复制到工作目录。用灰模视图标注肩、肘、腕、髋、膝、踝等位置，结合侧视深度、网格截面和参考图填写坐标。头大、腿短、手臂下垂、带帽或长尾时尤其要重测。

- `meshes` 是参与绑定的网格对象名数组，空数组表示场景中的全部网格。确认没有底座、其他角色、隐藏副本或工作灯架。输入必须是本次检查得到的静态 BLEND。先在副本中处理非正缩放、已用修改器、动画、约束和已有蒙皮。
- `yaw` 是绕 Z 轴旋转的角度。目标 Z 向上，角色面对 −Y，角色左侧为 +X。先将世界顶点绕原点转过 yaw，然后按所有入选网格的联合包围盒归一。原点是包围盒底面中心。设转后坐标为 p，底面中心为 c，高度为 h，每个关节点填 `(p-c)/h`。实际输出高度为 `height` 米。长尾会改变前后中心，勿把 Y 默认成零。
- 从骨盆中心 pelvis、颈根 neck、头根 head 到头顶 crown 拟合脊柱。左右对称点只填角色左侧。肩肘腕到指尖依次为 shoulder、elbow、wrist、fingers，髋关节到脚尖依次为 hip、knee、ankle、ball、toe。膝盖稍向前，肘部稍向后，避免完全共线。以手臂姿态为准，勿把垂手人物的肘腕定在肩高。
- `arm_clearance` 控制手臂离身余量。圆肚子可适当加大并看实际摆臂。可选 `tail` 按尾根至尾尖填一串三维坐标，相邻点生成一段。随动为附加摆动。长耳、长衣、翅膀仍需专门权重或辅助骨。
- `rigid` 可填 `{"Eye.L":"DEF-spine.006","Eye.R":"DEF-spine.006"}` 一类逐对象映射。只在确认为独立刚性部件时使用。可用骨名见绑定副本或 Blender 诊断。不要把整层衣服当成刚性挂件。

## 权重与动作

Rigify Basic Human 生成编辑控制器，默认热扩散蒙皮。脚掌 IK、手臂 FK，固定肩胯层级后烘焙变形骨，每点最多四个有效影响。rig.py 自动执行同目录的 motion.py 和 bake.py，无需单独调用。每个步骤输出到新目录。

若出现 unweighted vertices，检查 weights-review.blend 和日志里的具体对象。先确认骨骼位置、双层面和几何间隙。孤立扣件适合 rigid，独立衣物可从近邻躯干传递权重。对于骨段位置合理但热扩散漏掉的散件，可带 `--fill-gaps` 重试。这仅按邻近骨段补空白点，会在 rig.json 中记录数量。检查两腿、手指、眼睑和尾根，距离接近不代表应当绑定。若仍错绑，在 bound.blend 中修正并重新烘焙，或把专用权重逻辑写进本次工作目录的脚本副本。

`assets/motion/poses.json.gz` 仅含已采样的骨骼数据，离线可用。行走来自 Kay Lousberg 的 [KayKit 1.1](https://kaylousberg.itch.io/kaykit-character-animations) Walking_A。待机、冲刺和跳跃来自 [Quaternius Universal Animation Library Standard](https://quaternius.com/packs/universalanimationlibrary.html) 的 Idle_Loop、Sprint_Loop、Jump_Start、Jump_Loop、Jump_Land。两个包的 CC0 许可随输出保留。角色本身按实际来源判断授权。

通用输出为 Idle、Walk、Run、JumpStart、JumpLoop、JumpLand，适配范围是常规双足身体。循环动作使用原地位移，游戏控制器推进位置。冲刺起步和刹车由过渡处理。若要求雪团那样专门的起跑、收步、睫毛或特殊摆尾，从目标工程已有素材映射并单独验证。不要为缺失片段简单改名。

## 已有骨架

保留源文件、骨架休息姿势、动作、形态和比例。对照头、脊柱、骨盆、左右臂腿和脚掌，不依赖同名。按目标休息矩阵校正源骨轴与旋转，缩放骨盆位移而非骨长，按脚掌支撑段校准步距。Humanoid 可用有效 Avatar，非标准比例优先在 Blender 用约束或目标骨骼控制器重定向。烘焙后关闭额外约束，FBX 仅选择目标变形骨架与实际网格，避免把元骨架或控制器一起导出。为选定动作单独建立同名 NLA 条带，关掉 All Actions 和叶骨，保留颜色、UV 与形态键。回读动作、权重与首尾帧，再看游戏。不要用静态模型工具覆盖已经工作的绑定。

### 只检查现有绑定

从 report.json 选择身体网格名，替换下面的 Body。在单独的 Blender 后台进程里抽样，不会保存场景改动。

```bash
"$BLENDER" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P "$SKILL/scripts/check_motion.py" -- --input "$WORK/check/model.blend" \
  --mesh "Body" --out "$WORK/motion.json"
```

检查 unweighted、moving_bones 和 max_local_shift。动作名称和帧数只能说明有片段。工具对每条单对象骨骼动作最多采样 61 帧，记录骨骼变化和相对首帧的网格局部最大位移。若有多件服饰，分别检查。静态片段、全靠根节点移动、非权重绑定、约束驱动、多槽位或多骨架混用时，结合 skip 和实际回放判定，不凭单项数值决定重绑。
