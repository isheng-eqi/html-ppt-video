# analysis.json 解读指南

## 结构

```json
{
  "video": { ... },       // ffprobe 元数据
  "global": { ... },      // 聚合全局风格（配色/亮度/密度）
  "frames": [ ... ],      // 逐帧色彩+几何统计
  "motion": { ... },      // 帧差运动数据
  "scenes": [ ... ]       // 逻辑场景分段
}
```

## 关键字段

### global.edge_density_max — 决定元素密度
- 1-2: 每页 1-3 个元素
- 3-4: 每页 2-4 个元素
- 5+: 每页 5-8 个元素

### purple_curve[i] — 第 i 页的紫色比例
- <3%: 留白呼吸页
- 3-8%: 紫色暗示
- 8-15%: 紫色上升
- 15-20%: 紫色爆发
- >20%: 峰值（允许粉色）

### motion.rhythm_type — 动画速度
- gentle_flow (max<15%): 慢速淡入（0.8s）
- smooth_rhythm: 平衡（0.5s）
- pulsed_wave (variance>100): 快照入（0.4s）
- violent_burst (max>50%): 快照入且有弹性回弹

### scenes[].duration — 场景持续时长
- 决定对应幻灯片的停留时间
- 长的场景 = 让观众多看一会

## 手动覆盖

分析数据只是起点。用户可以要求：
- "这页太密" → edge_density 超控为 1-3
- "紫色不够" → 把 purple_curve 对应节点加 10-15
- "动画太慢" → 改动画时长
- "换成暗色" → 色板映射到暗色变体

## 3D 模式特殊处理

3D 模式下 purple_curve 映射为每个场景的 burst intensity：
- purple > 15% → 高爆发（光环扩张 2×, 粉色粒子）
- purple = 8-15% → 中爆发
- purple < 3% → 极静（留白场景）

参见 [[3d-lessons]]。
