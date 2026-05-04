# content.html 可用 CSS class 参考

## 布局

| Class | 用途 | 示例 |
|-------|------|------|
| `.branch-grid` | 两列分支对比网格 | `<div class="branch-grid">` |
| `.branch-card` | 分支卡片（放在 grid 内） | `<div class="branch-card">` |
| `.step-card` | 步骤/讲解卡片 | `<div class="step-card">` |

## 内容元素

| Class | 用途 | 示例 |
|-------|------|------|
| `.sub-step` | 子步骤（带左边框） | `<div class="sub-step">` |
| `.expr` | 表达式徽章（等宽字体） | `<span class="expr">89 + 8 + 3</span>` |
| `.formula` | 公式块 | `<span class="formula">f(n) = f(n-1) + f(n-2)</span>` |
| `.badge` | 强调标签 | `<span class="badge">必须用 55！</span>` |
| `.hl` | 行内高亮 | `<span class="hl">斐波那契数列</span>` |
| `.info-box` | 信息提示条 | `<div class="info-box">⚠️ 注意...</div>` |

## 数字卡片

```html
<div class="num-cards">
  <span class="num-card special">1</span>
  <span class="num-card">2</span>
  <span class="num-card">3</span>
</div>
```

## 结果展示

```html
<div class="result-section">
  <h2>🎉 答案</h2>
  <span class="result-count">9 种</span>
  <div class="result-grid">
    <div class="result-item">89 + 8 + 3</div>
    <div class="result-item">89 + 8 + 2 + 1</div>
  </div>
</div>
```

## 表格

```html
<table class="calc-table">
  <thead><tr><th>长度</th><th>数量</th></tr></thead>
  <tbody>
    <tr><td>1</td><td>2</td></tr>
    <tr class="row-target"><td>10 🎯</td><td>144</td></tr>
  </tbody>
</table>
```

## 折叠面板

```html
<details open>
  <summary>🌿 分支标题</summary>
  <div>内容...</div>
</details>
```

## 青龙题专用

```html
<span class="dragon-block valid">
  <span>0</span><span>1</span><span>0</span>
</span>
<span class="dragon-block invalid">
  <span>1</span><span>1</span><span>0</span>
</span>
```

## 注意事项

- 尽量用 class，少写 inline style
- inline style 仅用于个别微调（margin、个别颜色）
- 颜色会自动跟随主题，不需要手动指定主题色相关颜色
