# 3D 动态图形开发实战经验（太原理工大学项目）

## 学到的教训

### 几何体朝向
- CircleGeometry / PlaneGeometry 默认面朝 +Z，摄像机必须在 -Z 侧
- CylinderGeometry 沿 Y 轴，正对 Z 轴时需要旋转
- 所有材质必须 side: DoubleSide，否则转过去就消失

### 校徽建模
- 不要深色底盘 — 校徽是线条信息
- 纯 Torus 环 + Circle 贴面结构
- 透明纹理用 Python 预处理：白底 → alpha=0
- base64 内嵌避免 file:// 下浏览器拦截
- 前后对称（正面放 Circle，背面同位置放一个 rotation.y=PI 的）
- 校徽初始面向：seal.rotation.y = Math.PI（翻转朝向摄像机）

### 纹理加载
- 禁止用 TextureLoader.load()（file:// 下被拦截）
- 必须用 Image() + Canvas 中转 + CanvasTexture
- setTimeout 延迟 200ms 确保 DOM 就绪
- 高分辨率 400px+ 避免模糊

### 字体
- 不允许 Google Fonts / fonts.font.im CDN — 阻塞加载
- 不允许 document.fonts.ready — 永不 resolve
- 用系统字体 Microsoft YaHei / PingFang SC

### 渐进开发
- 加橙色参考球先确认渲染管线 OK
- 逐场景加内容，确认渲染后再加下一个
- 场景内容用 SC[sceneIdx] = [objects...] 组织
- 切换时全部隐藏再显示当前

### Three.js 材质
- MeshToonMaterial gradientMap 是水平方向（width=128, height=4）
- MeshBasicMaterial 不受光，适合纹理贴面
- MeshStandardMaterial(metalness:0.5) 金属感线条
- 管径 0.005-0.014 才显得精致

### 渲染设置
- ACESFilmicToneMapping + exposure 1.05-1.08
- PCFSoftShadowMap
- setClearColor 比只设 scene.background 可靠
- Fog 距离 20-55

### 状态机
- 五态循环: Reveal→Orbit→Burst→Return→Quiet
- 或按场景序列: DURS=[...]+ACC=[...] 时间线

### 粉色规则
- 只在最高能量场景（CUBA 双冠王）出现
- 对应视频中 pink>0 仅 t=7.3s 和 t=31.1s

### 调试
- F12 Console 看日志
- 每个场景放一个场景名标签（HTML 元素）确认状态机在跑
- Ctrl+F5 强刷新（不用普通刷新）
