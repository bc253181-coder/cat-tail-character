# 猫尾角色 · 网页里的 3D 捏人

**[在线体验 →](https://bc253181-coder.github.io/cat-tail-character/)**　·　A rigged, customizable 3D character in the browser (three.js).

![正面、侧面、背面、走路、叉腰和脸部](images/overview.jpg)

人物是按角色三视图建模的成年角色。全部是真实几何体（约 73 万三角面，头发和尾毛一根根建出来），没有使用图片贴图，格子衬衫和丝袜的透明感由着色器实时计算。

## 能做什么

- 拖动旋转、缩放
- 站立、走路、叉腰、挥手，尾巴持续摆动（102 根骨骼，动作实时计算）
- 捏人：身材、脸型、五官、头发共 41 个参数，可以拉滑杆，也可以直接拖模型上的白点
- 换发色、肤色、瞳色；预设、撤销、参数复制粘贴，刷新后保留

![捏人面板和拖动点](images/editor.jpg)
![同一套参数捏出的几张脸](images/faces.jpg)

## 本地运行

```bash
python -m http.server -d docs 8000
```

打开 <http://localhost:8000>。three.js 从 jsDelivr 加载，需要联网。

## 目录

| 位置 | 内容 |
|---|---|
| `docs/` | 网页本体（GitHub Pages 直接发布这个目录） |
| `docs/shape.js` | 捏人：每个参数是一个空间变形场，身体、衣服、头发、骨骼套同一个场 |
| `docs/anim.js` | 步态、尾巴、裙摆求解；网页和离线检查共用 |
| `src/` | Blender 无界面建模脚本和穿模检查 |
| `ue/` | 在虚幻引擎里生成 MetaHuman 底模的脚本和参数 |

## 重新生成模型

只改网页不需要这一步。需要 Blender 4.2、Python 3（带 numpy）、Node.js，以及带 MetaHuman 插件的 Unreal Engine 5.9。

1. 在虚幻编辑器里依次运行 `ue/export_presets.py`、`ue/build_base.py`，得到 `ue/out/` 下的 FBX 和关键点。仓库不附带这些原始文件。
2. 在 Git Bash 或 Linux/macOS 终端里：

```bash
BLENDER=/path/to/blender bash build.sh
```

穿模检查：

```bash
npm install
BLENDER=/path/to/blender bash check.sh
```

`python src/jobs.py` 会生成几十组极端参数（`build/jA.json`、`build/jB.json`），传给 `check.sh` 即可逐组检查。每组中间文件较大，留意磁盘空间。

说明：Blender 这一段在 Windows 上从本仓库完整跑通过；`ue/` 里的两个脚本是开发时用的原样版本，没有在本仓库目录里重新跑过。

## 许可

- 代码：[MIT](LICENSE)
- `docs/model.json`、`docs/rig.json`：基于 MetaHuman 修改，**不在 MIT 范围内**，且不得用于训练 AI。见 [MODEL_LICENSE.md](MODEL_LICENSE.md)。
- 页面使用 [three.js](https://github.com/mrdoob/three.js)（MIT）和 Noto Sans SC 字体（OFL）。
