---
name: html-ppt-video
description: Video → HTML PPT converter. Extract keyframes, analyze color palette + motion rhythm + visual style, then generate an HTML presentation matching the video's aesthetics. Supports iterative refinement — the HTML is never a fixed template, always regenerated per analysis. When user mentions "分析这个视频" "视频转PPT" "根据视频做网页" "提取视频风格" "视频色彩分析" or puts a video file and asks for a matching HTML page.
---

# html-ppt-video — Video-to-HTML 动态图形引擎

把视频的视觉 DNA（配色、运动节奏、空间密度、场景结构）提取出来，
生成风格匹配的 HTML 演示。支持两种输出模式：

- **PPT 模式**：HTML/CSS 幻灯片，每页对应视频的一个节奏节点
- **3D 模式**：Three.js 连续空间，校徽/logo 为锚点，几何体环绕展开

## Philosophy

- **视频是唯一的设计规范。** 每帧数据决定配色/密度/节奏，不用模板。
- **一次分析，持续迭代。** 跑完管线得到一个可工作的 HTML，然后按用户反馈逐页调整。
- **渐进开发。** 3D 模式必须逐场景加，确认每个场景渲染正确后再加下一个。禁止一次性堆完所有代码然后找不到 bug。
- **几何体表达信息，不堆文字。** 参考 C4D 三渲二的动态图形理念。

## 输出模式

### 模式 A: PPT 幻灯片（`generate_html.py`）

用视频分析数据驱动 CSS 动画幻灯片。每页元素数量、紫色密度、动画速度
全部由 analysis.json 决定。适合信息密度较高的演示。

### 模式 B: 3D 动态图形（`build.py` → Three.js）

用校徽/logo 作为中心锚点，纯几何体（环/球/方块/纽结）在
三维空间中展开。摄像机平滑移动，场景按视频节奏切换。
适合纯视觉体验、品牌展示。

---

## 模式 B 开发规范（从太原理工大学项目总结）

### 几何体朝向（重要！最容易出错的点）

| 几何体 | 默认朝向 | 摄像机位置 |
|--------|---------|-----------|
| CircleGeometry | 面朝 +Z | 摄像机放 -Z 侧，lookAt(0,0,0) |
| PlaneGeometry | 面朝 +Z | 同上 |
| CylinderGeometry | 沿 Y 轴 | 侧看只有边，正看需旋转 π/2 |
| TorusGeometry | XY 平面 | 正面可见 |

**所有材质必须设置 `side: THREE.DoubleSide`**，否则旋转 90° 后消失。

### 校徽/Logo 建模

1. **不要用填充色底盘** — 校徽是线条信息，深色底盘会吃掉纹理
2. **纯环形结构** — 用 TorusGeometry 逐层建模，管径 0.005-0.014
3. **线条颜色要有层次对比** — 用深蓝/中蓝/浅蓝区分外框/装饰环
4. **透明纹理贴中心圆** — 用 CircleGeometry + MeshBasicMaterial + CanvasTexture
5. **前后对称** — DoubleSide 材质，旋转时背面也可见
6. **校徽纹理预处理**：
   ```python
   from PIL import Image
   # 白底变透明
   img = Image.open('logo.png').convert('RGBA')
   arr = np.array(img)
   bg_mask = (arr[:,:,0] > 230) & (arr[:,:,1] > 230) & (arr[:,:,2] > 230)
   arr[bg_mask, 3] = 0  # alpha = 0
   Image.fromarray(arr).save('logo_alpha.png')
   ```

### 图片加载

- **本地 file:// 下禁止用 `new TextureLoader().load()`** — 浏览器安全策略拦截
- **必须用 base64 内嵌**：
  ```python
  import base64
  with open('logo_alpha.png', 'rb') as f:
      b64 = base64.b64encode(f.read()).decode()
  logo_url = 'data:image/png;base64,' + b64
  ```
- **JS 中用 `new Image()` + `CanvasTexture` 加载**，不用 TextureLoader
- **`setTimeout(..., 200)` 延迟加载纹理**，确保 DOM 就绪

### 字体

- **禁止用 Google Fonts / fonts.font.im CDN** — 会阻塞启动
- **用系统自带字体**：`'Microsoft YaHei','PingFang SC',sans-serif`
- **禁止 `document.fonts.ready`** — 永不 resolve 会导致页面卡死
- **3D 纹理文字用 Canvas 绘制**，字体同上

### Three.js 材质细节

- **MeshToonMaterial 的 gradientMap 是水平方向（U 轴）**：
  ```javascript
  var gradCanvas = document.createElement('canvas');
  gradCanvas.width = 128; gradCanvas.height = 4; // 水平
  var ctx = gradCanvas.getContext('2d');
  var grad = ctx.createLinearGradient(0, 0, 128, 0); // 从左到右
  ```
- **MeshBasicMaterial 不给光照** — 始终可见，适合纹理贴面
- **MeshStandardMaterial(metalness:0.5)** — 金属感线条
- **DoubleSide 必须** — 所有几何体都要

### 渐进开发流程（3D 模式）

```
Step 1: 先用橙色球确认渲染管线 OK
        ↓
Step 2: 建校徽模型，确认正反面/纹理正确
        ↓
Step 3: 加第 1 个场景内容，确认能显示
        ↓
Step 4: 用户确认后再加第 2 个场景
        ↓
... 逐场景叠加直到全部完成
```

**禁止一次写完所有场景再调试。** 出问题时无法定位。

### 动画状态机

五态循环：
```
REVEAL (2.5s) → ORBIT (9s) → BURST (3.8s) → RETURN (3s) → QUIET (6s) → 循环
   校徽渐现        平稳旋转      光环爆开外扩     光环回缩        极轻微呼吸
```

或者按场景序列：
```javascript
var DURS = [4.5, 5.5, 4.5, 5, 5.5, 6, 5, 5.5]; // 每个场景的秒数
var ACC = [0]; for(var i=1;i<=8;i++) ACC.push(ACC[i-1]+DURS[i-1]);
var TOTAL = ACC[8];
```

### 场景内容组织

每个场景的内容放在独立的 Group 中，通过 `visible` 切换：

```javascript
var SC = [
  [],           // 0: 标题 (校徽本身就够)
  s1_dots,      // 1: 1902 — 5颗球绕行
  s2_boxes,     // 2: 四校区 — 4个方块
  // ...
];
```

切换时隐藏所有 → 显示当前：
```javascript
SC.forEach(function(arr){ arr.forEach(function(o){ o.visible = false; }); });
SC[sceneIndex].forEach(function(o){ o.visible = true; });
```

### 颜色使用规则

- **粉色只在最高能量场景出现**（对应视频中粉色仅 t=7.3s 和 t=31.1s）
- **紫色密度曲线** 控制每个场景的爆发强度
- **白底浅紫背景** — 匹配 C4D 三渲二的干净画风

### 渲染调教

- `toneMapping: THREE.ACESFilmicToneMapping`
- `toneMappingExposure: 1.05-1.08`
- `shadowMap: PCFSoftShadowMap`
- 设置 `renderer.setClearColor(bg, 1)` 而不是只设 scene.background
- Fog 距离要大（20-55），不要太近

---

## 模式 A 开发规范（PPT 幻灯片）

### 文字渲染

- **中文必须用 HTML 叠层**，不要用 Canvas 纹理（模糊、分辨率低、受光照影响）
- Three.js 只做背景几何体动效
- HTML 文字层 `.slide { opacity: 0; transition: .7s; }` 配合 JS 切换

### 幻灯片结构

每页对应紫色曲线一个节点：
- white_gap (purple < 3%) → 留白呼吸页
- purple_peak (purple > 20%) → 高能粉色页
- 中间值 → 逐步增加元素密度

### 动画参数

| 视频 edge_density | 每页元素数 | 动画速度 |
|-------------------|-----------|---------|
| 1-2 (极稀疏) | 1-3 个 | 0.6s snap-in |
| 3-4 (稀疏) | 2-4 个 | 0.5s balanced |
| 5+ (密集) | 5-8 个 | 0.8s smooth fade |

---

## The Pipeline (视频分析)

```
VIDEO_FILE
  ↓
[1] keyframe_extract    →  N PNG frames @ even intervals
  ↓
[2] color_analyze       →  per-frame palette (RGB histogram + dominant colors)
  ↓                        per-frame purple/pink/warm/cool ratios
[3] motion_analyze      →  frame-diff motion map (0-100% per interval)
  ↓                        scene boundaries (cut points)
  ↓                        motion rhythm (wave peaks + valleys)
[4] style_identify      →  visual technique tags for each frame
  ↓                        global traits: dark/bright, sparse/dense, warm/cool
  ↓                        purple pulse curve (0→25→0→12→0% etc.)
[5] generate_html       →  matching html-ppt-skill theme + layouts
  ↓                        purple density per slide
  ↓                        element count per slide (sparse = 1-3, dense = 5-8)
  ↓                        animation timing (snap-in vs slow fade)
  ↓                        pink usage (only on high-purple slides)
HTML_FILE
```

### Step 1-2: 分析视频

```bash
python scripts/analyze.py --video "<path>" --output "out_dir" --mode full
```

### Step 3: 生成 HTML

**PPT 模式：**
```bash
python scripts/generate_html.py --analysis analysis.json --output index.html
```

**3D 模式：**
```bash
python build.py  # 生成 motion.html
```

---

## 常见问题速查

| 症状 | 原因 | 解决 |
|------|------|------|
| 什么都看不到 | CircleGeometry 面朝 +Z，摄像机在 +Z | 摄像机移到 -Z 侧 |
| 几何体旋转 90° 后消失 | 材质没设 DoubleSide | 所有材质加 `side: DoubleSide` |
| 页面一直转圈 | 外部字体 CDN 卡住 | 去掉 `<link>` 字体，用系统字体 |
| 纹理加载失败 | file:// 下浏览器拦截 | base64 内嵌到 HTML |
| 校徽像黑白圆 | 白底没做透明处理 | Python 提取 alpha 通道 |
| HTML 文字模糊 | 用 Canvas 纹理渲染中文 | 改用 CSS 叠层 |
| MeshToonMaterial 颜色奇怪 | gradientMap 方向错了 | 必须水平方向（U 轴） |
| 校徽旋转后背面是空的 | 只有前面一层 Circle | 前后各放一层，或 DoubleSide |
| 3D 线条太粗 | tube 默认值太大 | 用 0.005-0.014 细管径 |
| build.py 生成后浏览器不刷新 | 缓存 | Ctrl+F5 强刷新 |
| 一次加太多场景找不到 bug | 过度开发 | 逐场景加，每个确认后再下一个 |

---

## Output Structure

```
output/
├── analysis.json           # 视频分析数据
├── frames/                  # 关键帧 PNG
├── logo_alpha.png           # 透明背景校徽
├── build.py                 # 3D 模式生成脚本
├── motion.html              # 3D 动态图形（自包含）
├── index.html               # PPT 幻灯片（自包含）
└── README.md                # 生成说明
```

---

## Tips

1. **信任数据。** 视频 purple=24% 的地方，那个场景就该是紫色峰值。
2. **极简胜。** edge_density=1-3 的视频，每页 1-3 个视觉元素最好看。
3. **不用纯黑。** 现代设计用深紫或深蓝，不要 #000。
4. **粉色克制。** 粉色只在能量峰值用，不要滥用。
5. **节奏对齐。** 视频的 32%→66%→9% 波浪，幻灯片时间要对应。
6. **渐进开发。** 尤其是 3D 模式，一个场景一个场景叠加验证。
7. **浏览器强刷新。** 每次改 HTML 后 Ctrl+F5，否则看到的是缓存。
8. **先验证渲染。** 新加东西时先放个橙色球确认管线通了。
