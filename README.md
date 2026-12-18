# gensenabout

## 雪团 · Windbell

[完整资源与还原说明](snow/) · [下载 FBX](https://raw.githubusercontent.com/huangcongqiang/gensenabout/main/snow/models/SnowIdle.fbx) · [下载 GLB](https://raw.githubusercontent.com/huangcongqiang/gensenabout/main/snow/models/Snow-Motion.glb)

![雪团在 Unity 中的待机、行走、冲刺和跳跃](snow/preview.jpg)

完整存档包含原始模型与三视图、修复及眨眼工程、Rigify 绑定与动作、Unity 工程和 Mac 试玩程序。约 241 MiB，按 31 卷存放。进入 [snow 目录](snow/) 查看合并与校验方法。

## 角色修复、绑骨与 Unity 试玩

[character-to-unity](skills/character-to-unity/SKILL.md) 是一个可在本地运行的 Codex 技能。它会先检查角色模型，已有蒙皮和动作时优先复用。未绑定的对称双足角色可按体型调整关节点，用 Rigify 生成骨架，再适配待机、行走、冲刺和跳跃动作。

![两种角色的 Unity 播放器实测，依次为待机、行走、冲刺和跳跃](docs/character-to-unity-20261218.jpg)

上排为去除原骨架后重新绑定的人形模型，下排为复用已有动作的白熊。两种角色均通过独立 Mac 播放器自动回放。技能压缩包包含工具与动作数据，雪团角色和游戏工程请从上方单独下载。

### 安装与使用

1. [下载技能压缩包](https://github.com/huangcongqiang/gensenabout/raw/refs/heads/main/downloads/character-to-unity-20261218.zip)，解压后把整个 `character-to-unity` 文件夹放在 `~/.codex/skills/`。若已有同名技能，先备份旧版。
2. 确认 `~/.codex/skills/character-to-unity/SKILL.md` 存在。也可以直接从本仓库的 [skills 目录](skills/) 复制该文件夹。
3. 新建 Codex 会话，附上模型和可选的参考图，输入下面这句话。

> 使用 $character-to-unity 检查并修复这个角色，保留可用的骨骼和动作，补齐待机、行走、冲刺和跳跃，放进 Unity 让我试玩。

只需要检查时，可以说「先看这个模型有没有骨骼，走跑跳能不能用，给我三视图，不启动 Unity」。

### 运行环境与操作

- 本次验证环境为 macOS、Python 3、Blender 4.5.18 LTS 和 Unity 6000.3.30f1。重新绑骨需要 Rigify。独立试玩需要已激活的 Unity 编辑器和 Mac 构建支持。
- 支持检查 GLB、glTF、FBX、OBJ、BLEND。双足模板要根据每个角色的肩、肘、膝、踝等位置调整。粘连的肢体、缺失的眼睑和非人形骨架需单独处理。
- 独立试玩构建成功后双击 `Play.command`。WASD 移动，Shift 冲刺，空格跳跃，鼠标拖动旋转视角，滚轮缩放，R 回中，H 隐藏提示。

### 资料与来源

[模型检查与修复](skills/character-to-unity/references/repair.md) · [骨骼与动作](skills/character-to-unity/references/rigging.md) · [Unity 试玩与项目接入](skills/character-to-unity/references/unity.md)

行走取自 [KayKit](skills/character-to-unity/assets/motion/KayKit.txt)，待机、冲刺和跳跃取自 [Quaternius](skills/character-to-unity/assets/motion/Quaternius.txt)。这两组动作素材采用 CC0，来源说明随技能保留。

2026-12-18 版技能压缩包 SHA-256 为 `071fdd8a6acf1baad98db322f4b8b1581af2540559870f1143029fe1b736d457`。
