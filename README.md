# html-ppt-video

Video → HTML PPT 动态图形引擎。把视频的视觉 DNA（配色、运动节奏、空间密度、场景结构）提取出来，生成风格匹配的 HTML 演示。

## 理念

- **视频是唯一的设计规范。** 每帧数据决定配色/密度/节奏，不用模板。
- **一次分析，持续迭代。** 跑完管线得到一个可工作的 HTML，然后按用户反馈逐页调整。
- **渐进开发。** 3D 模式必须逐场景加，确认每个场景渲染正确后再加下一个。
- **几何体表达信息，不堆文字。** 参考 C4D 三渲二的动态图形理念。

## 两种输出模式

### 模式 A: PPT 幻灯片

用视频分析数据驱动 CSS 动画幻灯片。每页元素数量、紫色密度、动画速度全部由 `analysis.json` 决定。适合信息密度较高的演示。

### 模式 B: 3D 动态图形

用校徽/logo 作为中心锚点，纯几何体（环/球/方块/纽结）在三维空间中展开。摄像机平滑移动，场景按视频节奏切换。适合纯视觉体验、品牌展示。

## 流水线

```
VIDEO_FILE
  ↓
[1] keyframe_extract →  N PNG frames @ even intervals
  ↓
[2] color_analyze    →  per-frame palette (RGB histogram + dominant colors)
  ↓
[3] motion_analyze   →  frame-diff motion map, scene boundaries, rhythm
  ↓
[4] style_identify   →  visual technique tags, purple pulse curve
  ↓
[5] generate_html    →  matching theme + layouts + animations
  ↓
HTML_FILE
```

## 快速开始

### 1. 分析视频

```bash
python scripts/analyze.py --video "path/to/video.mp4" --output "output_dir"
```

输出 `output_dir/analysis.json` + 关键帧图片。

### 2. 生成 HTML PPT

```bash
python scripts/generate_html.py --analysis output_dir/analysis.json --output index.html
```

生成自包含的 `index.html`，在浏览器中直接打开即可。

### 3. 诊断环境

```bash
python scripts/analyze.py --diagnose
```

## 依赖

- Python 3.8+
- [ffmpeg](https://ffmpeg.org/)（需在 PATH 中）
- [Pillow](https://python-pillow.org/)：`pip install Pillow`

## 目录结构

```
html-ppt-video/
├── SKILL.md                  # Claude Code skill 定义
├── README.md                 # 本文件
├── scripts/
│   ├── analyze.py            # 视频分析管线（关键帧/色彩/运动/风格）
│   └── generate_html.py      # 分析数据 → HTML PPT 转换器
├── references/
│   ├── analysis-guide.md     # analysis.json 字段解读指南
│   └── 3d-lessons.md         # 3D 动态图形开发实战经验
├── templates/                # 模板目录（预留）
└── data/                     # 用户生成数据（不纳入版本控制）
```

## analysis.json 关键字段

| 字段 | 说明 |
|------|------|
| `global.edge_density_max` | 决定每页元素数（1-2→1-3个, 5+→5-8个） |
| `purple_curve[i]` | 第 i 页的紫色密度（<3%=留白, >20%=粉色峰值） |
| `motion.rhythm_type` | 动画节奏（gentle_flow/smooth_rhythm/pulsed_wave/violent_burst） |
| `scenes[].duration` | 场景持续时长 |
| `frames[].technique` | 每帧的视觉手法标签 |

## 3D 模式关键规范

从实际项目总结的核心经验（详见 `references/3d-lessons.md`）：

- **纹理加载**: `file://` 下禁止用 `TextureLoader`，必须 base64 内嵌
- **字体**: 禁止 Google Fonts CDN，用系统字体 `Microsoft YaHei`/`PingFang SC`
- **材质**: 所有几何体材质必须 `DoubleSide`
- **几何体朝向**: CircleGeometry 面朝 +Z，摄像机放 -Z 侧
- **渐进开发**: 橙色球验证 → 校徽 → 场景1 → 场景2 → ... 逐场景叠加

## 常见问题

| 症状 | 原因 | 解决 |
|------|------|------|
| 什么都看不到 | CircleGeometry 面朝 +Z，摄像机在 +Z | 摄像机移到 -Z 侧 |
| 几何体旋转后消失 | 材质没设 DoubleSide | 所有材质加 `side: DoubleSide` |
| 页面一直转圈 | 外部字体 CDN 卡住 | 去掉字体 CDN 链接 |
| 纹理加载失败 | file:// 下浏览器拦截 | base64 内嵌到 HTML |
| HTML 文字模糊 | Canvas 纹理渲染中文 | 改用 CSS 叠层 |

## License

MIT
