# 雪团 · Windbell

**SnowIdle** 是 2026 年 12 月 18 日保存的可玩版本。完整存档包含角色原始素材、修复与绑定工程、动作资源、Unity 工程和 Mac 试玩程序。只想导入角色时可以单独取模型。

![雪团在 Windbell 中待机、走路、冲刺和跳跃](preview.jpg)

## 只取模型

- [下载 SnowIdle.fbx](https://raw.githubusercontent.com/huangcongqiang/gensenabout/main/snow/models/SnowIdle.fbx) 用于 Unity。包含 35 根骨骼、6 个眼睑形态和 8 段动作，分别为待机、走路、起跑、冲刺循环、收步、起跳、滞空和落地。游戏内的眨眼由 SnowPose 单独驱动。
- [下载 Snow-Motion.glb](https://raw.githubusercontent.com/huangcongqiang/gensenabout/main/snow/models/Snow-Motion.glb) 用于查看合并后的角色与动作。

## 取回完整存档

原始 ZIP 为 252,923,139 字节，分为 [31 个分卷](parts/)。不需要 Git LFS。请先合并，再解压，单独一卷无法恢复整个工程。

**macOS 或 Linux** 可单独[保存还原脚本](https://raw.githubusercontent.com/huangcongqiang/gensenabout/main/snow/restore.command)到空目录，在该目录运行下方命令。脚本会从本仓库下载缺少的分卷，先逐卷校验，再合并并校验 ZIP。中途断开可以重试。已有仓库副本时，直接在 snow 目录运行同一命令，分卷齐全即可离线还原。

```sh
sh restore.command
```

**Windows** 可以先[下载整个仓库](https://github.com/huangcongqiang/gensenabout/archive/refs/heads/main.zip)并解压，再用 7-Zip 打开 `snow/parts/Snow-Windbell-20261218-0032.zip.001`，提取完整内容。也可以在 snow 目录打开 **cmd.exe**，合并为原始 ZIP 后核对 SHA-256。

```bat
copy /b parts\Snow-Windbell-20261218-0032.zip.??? Snow-Windbell-20261218-0032.zip
certutil -hashfile Snow-Windbell-20261218-0032.zip SHA256
```

原始 ZIP 的 [SHA-256](Snow-Windbell-20261218-0032.zip.sha256) 为 `2a8ebcdb4075bd91cd5055ad95b524c6eaacb1771d87992e2ae89cea0946c34b`。[模型与分卷校验清单](SHA256SUMS) 可在 snow 目录用 `shasum -a 256 -c SHA256SUMS` 复核。

## 试玩与继续制作

解压后请保留 BearStudy 和 Windbell 两个目录的相对位置。存档根目录提供 README.md 和 554 个文件的 SHA256SUMS 清单。

- **Mac 试玩**　双击 `Windbell/试玩雪团.command`，直接打开应用会进入普通游戏。WASD 移动，按住 Shift 冲刺，空格跳跃，V 切换正面展示。展示模式下拖动鼠标环绕，滚轮缩放，空格暂停或继续。
- **角色源文件**　`BearStudy/Snow/Source` 保存原始网格与参考图，`Blink` 保存眼睑与眨眼工程，`Motion` 保存 Rigify 绑定、走跑、冲刺、跳跃和待机各阶段的 Blender 文件、脚本与预览。最终待机工程为 `Motion/Idle/Snow-Idle.blend`。原制作环境为 Blender 4.5.18。
- **Unity 工程**　`Windbell` 使用 Unity 6000.3.30f1 和 URP。首次打开可能需联网获取依赖。在 Mac 上进入该目录，运行 `Tools/windbell snow-build` 构建，运行 `Tools/windbell test-snow` 复测。保存时的回放记录位于 `Windbell/TestResults/20261218-002611/`。

动作来自 KayKit 和 Quaternius，来源及许可随存档保留在 `Motion/KayKit` 与 `Motion/Sprint/Quaternius` 中。动作素材的 CC0 许可只适用于相应素材。
