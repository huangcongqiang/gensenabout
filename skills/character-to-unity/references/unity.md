# 独立试玩和项目接入

## 生成独立 Mac 试玩

在技能目录下运行，输出路径必须尚未使用。脚本将输入复制到新工程，执行 Unity 6 本机构建和真实播放器回放。成功后可直接双击 Play.command，或在命令末尾加 `--launch`。

```bash
python3 scripts/preview.py --fbx "/path/Actor.fbx" --out "/path/test-01"
```

- 默认为 Mac 的 Unity Hub 6000.3.30f1，也可指定 `--unity /path/to/Unity.app` 或环境变量 UNITY_EDITOR。需已激活、装有 Mac 构建支持。保留原工程，避免让不同 Unity 实例同时打开同一路径。
- 采用自带骨架和权重的原地动画 FBX，默认匹配 Idle、Walk、Run、Jump，也识别 Idle_Loop、Walking_A、SprintLoop 和 JumpStart / JumpLoop / JumpLand。支持带 `|` 前缀的动作。重名时用 `--idle 'Rig|Idle' --walk 'Rig|Walk' --run 'Rig|Run' --jump 'Rig|Jump'` 明确选择。缺少必需片段会报错，静止 T 姿势无法通过变形测试。根位移请先烘焙为原地循环。
- `--yaw 180` 用于模型面向与移动方向相反的情况。默认待机高度归一至 1.85 米，技能导出的 character.fbx 自动读取同目录 rig.json 里的速度，其他文件默认走速 1.5、跑速 4.4 米每秒。可用 `--walk-speed` 和 `--run-speed` 按实际步幅覆盖。单条 Jump 默认以前约八成表现离地，剩余缓冲，按素材另行调整。
- `--colors auto` 将基础色贴图、材质颜色与顶点色相乘。色彩已完整烘焙到顶点时用 `--colors vertex`，不读顶点色时用 `--colors material`。可多次传 `--texture /path/filename.png` 拷入对应外部 PNG 或 JPEG，材质能否关联由 Unity 导入器决定。需检查实画面，特别是眼睛、半透明发片和材质槽。支持 Blink、Blink.L/R、eyeBlinkLeft/Right 形态及分段弧线，缺失时保留模型现状。
- 初始相机看向角色正面偏侧。WASD 按相机方向移动，Shift 加速，空格跳，鼠标拖动环绕，滚轮缩放，R 回中，H 切换提示。场地是平地动作检查台，包含模拟接触阴影，未实现碰撞关卡、地形 IK 或完整版 PBR 材质。
- 查看 Test/report.json、Test/Player.log、Editor.log，以及 idle、walk、run、jump、land 五张实机 PNG。报告检查四个阶段实际蒙皮顶点位移、运动距离、离地与回落、渲染可见性和错误。自动通过仍要确认面向、构图、贴地、循环保真和衣物穿插。失败时保留该次证据，在新的输出目录复测。

## 用户指定已有工程时

检查其控制器、骨骼、材质管线、Unity 版本、构建入口及测试，保持同一工程的正常玩法。将新角色放在独立目录或预览场景，沿用其渲染和输入。使用控制器负责位移时关闭根位移，使用动画根位移时避免同时用速度积分。Humanoid 需核对 Avatar 骨骼映射和 T 姿势，Generic 或 Legacy 使用匹配的骨骼路径。尾巴和表情要单独保留，避免面部曲线覆盖眨眼。

更新项目内必需动作检查和构建路径，避免覆盖原角色与原构建。按用户要求从真实入口测试。如果只能通过独立检查台，明确说明尚未接入指定工程。独立预览使用 Built-in 管线，不能把其材质直接复制到 URP / HDRP。
