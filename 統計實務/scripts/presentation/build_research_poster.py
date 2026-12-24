"""Build a self-contained 90 x 120 cm HTML research poster."""

from __future__ import annotations

import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "poster" / "dadaocheng_research_poster.html"


def forecast_chart() -> str:
    rows = [
        ("Ridge", 845.44, "#aec8bd"),
        ("GAM", 830.71, "#8db3a3"),
        ("XGBoost", 473.91, "#5d9c83"),
        ("加權 XGBoost", 440.28, "#075f51"),
    ]
    parts = ['<svg viewBox="0 0 600 232" role="img" aria-label="北門九場54時段模型平均絕對誤差比較，散場加權XGBoost最低，440.28人次">']
    for i, (label, value, color) in enumerate(rows):
        y = 25 + i * 48
        width = value / 900 * 335
        parts += [
            f'<text x="12" y="{y+23}" class="axis-label">{label}</text>',
            f'<rect x="155" y="{y}" width="{width:.1f}" height="31" rx="3" fill="{color}"/>',
            f'<text x="{165+width:.1f}" y="{y+23}" class="value-label">{value:,.0f}</text>',
        ]
    parts += ['<text x="155" y="228" class="chart-foot">MAE（人次／時段，越低越好）</text></svg>']
    return "".join(parts)


def arrival_chart() -> str:
    xvals = range(60)
    wide_raw = [math.exp(-0.5 * ((m + 0.5 - 30) / 20) ** 2) for m in xvals]
    narrow_raw = [math.exp(-0.5 * ((m + 0.5 - 30) / 5) ** 2) for m in xvals]
    wide = [v / sum(wide_raw) for v in wide_raw]
    narrow = [v / sum(narrow_raw) for v in narrow_raw]

    def path(values: list[float]) -> str:
        return " ".join(
            f'{"M" if i == 0 else "L"}{52+i*8.1:.1f},{158-v*1500:.1f}'
            for i, v in enumerate(values)
        )

    uniform = [1 / 60] * 60
    return f'''<svg viewBox="0 0 600 215" role="img" aria-label="同一小時總人數分配為均勻、寬峰與集中峰三種分鐘到達形狀">
      <text x="52" y="20" class="chart-foot">分鐘權重 p</text>
      <line x1="52" y1="158" x2="550" y2="158" class="axis"/>
      <line x1="52" y1="24" x2="52" y2="158" class="axis"/>
      <path d="{path(uniform)}" fill="none" stroke="#56929a" stroke-width="4"/>
      <path d="{path(wide)}" fill="none" stroke="#ce9b60" stroke-width="4"/>
      <path d="{path(narrow)}" fill="none" stroke="#b25f67" stroke-width="5"/>
      <text x="47" y="181" class="axis-label">0</text><text x="287" y="181" class="axis-label">30</text><text x="530" y="181" class="axis-label">60 分</text>
      <line x1="55" y1="203" x2="80" y2="203" stroke="#56929a" stroke-width="5"/><text x="86" y="208" class="legend">均勻</text>
      <line x1="205" y1="203" x2="230" y2="203" stroke="#ce9b60" stroke-width="5"/><text x="236" y="208" class="legend">寬峰</text>
      <line x1="355" y1="203" x2="380" y2="203" stroke="#b25f67" stroke-width="5"/><text x="386" y="208" class="legend">集中峰</text>
    </svg>'''


def queue_chart() -> str:
    rows = [("均勻", 557, "#56929a"), ("寬峰", 764, "#ce9b60"), ("集中峰", 2373, "#b25f67")]
    parts = ['<svg viewBox="0 0 600 215" role="img" aria-label="2024年8月10日北門最大候車隊伍，均勻557人、寬峰764人、集中峰2373人">']
    for i, (name, count, color) in enumerate(rows):
        x = 40 + i * 190
        h = count / 2400 * 130
        parts += [
            f'<rect x="{x+32}" y="{166-h:.1f}" width="96" height="{h:.1f}" rx="5" fill="{color}"/>',
            f'<text x="{x+80}" y="{150-h:.1f}" text-anchor="middle" class="value-label">{count:,}</text>',
            f'<text x="{x+80}" y="196" text-anchor="middle" class="axis-label">{name}</text>',
        ]
    parts += ['<line x1="25" y1="166" x2="570" y2="166" class="axis"/></svg>']
    return "".join(parts)


def dispatch_chart() -> str:
    points = [
        (0.0, 3.895, "原班表", "#4b665d"),
        (0.081719, 3.688, "λ=0.25", "#89ad99"),
        (2.187184, 2.901, "λ=1", "#075f51"),
        (5.715519, 2.481, "λ=2.5", "#b25f67"),
    ]
    parts = ['<svg viewBox="0 0 600 290" role="img" aria-label="八場合計班表方案的可變營運成本增加與平均候車取捨">']
    for yval in (2.5, 3.0, 3.5, 4.0):
        y = 215 - (yval - 2.3) / 1.8 * 175
        parts += [f'<line x1="68" y1="{y:.1f}" x2="560" y2="{y:.1f}" class="gridline"/>', f'<text x="10" y="{y+5:.1f}" class="tick">{yval:.1f}</text>']
    for xval in (0, 2, 4, 6):
        x = 68 + xval / 6 * 492
        parts += [f'<text x="{x:.1f}" y="241" text-anchor="middle" class="tick">{xval}</text>']
    parts += ['<line x1="68" y1="215" x2="560" y2="215" class="axis"/>']
    for i, (cost, wait, label, color) in enumerate(points):
        x = 68 + cost / 6 * 492
        y = 215 - (wait - 2.3) / 1.8 * 175
        parts += [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="{color}" stroke="white" stroke-width="2"/>']
        if i == 0:
            parts += [f'<text x="{x+12:.1f}" y="{y-16:.1f}" class="axis-label">{label}</text>']
        elif i == 1:
            parts += [f'<text x="{x+17:.1f}" y="{y+26:.1f}" class="axis-label">{label}</text>']
        elif i == 3:
            parts += [f'<text x="{x-7:.1f}" y="{y-18:.1f}" text-anchor="end" class="axis-label">{label}</text>']
        else:
            parts += [f'<text x="{x+14:.1f}" y="{y-10:.1f}" class="axis-label">{label}</text>']
    parts += ['<text x="306" y="282" text-anchor="middle" class="chart-foot">可變營運成本增加（百萬元；八場合計）</text>',
              '<text x="15" y="19" class="chart-foot">平均候車（分鐘）</text></svg>']
    return "".join(parts)


STYLE = r"""
@page { size: 900mm 1200mm; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { background: #e7ece8; color: #1f3530; }
.poster {
  width: 900mm; height: 1200mm; margin: 0 auto; overflow: hidden;
  background: #fff; padding: 32mm 40mm 27mm;
  font-family: "DFKai-SB", "標楷體", "KaiTi", serif;
  font-size: 22pt; line-height: 1.32;
  display: flex; flex-direction: column; gap: 10mm;
}
.masthead { display: grid; grid-template-columns: 1fr 176mm; gap: 24mm; min-height: 111mm; align-items: center; }
.eyebrow { font-size: 18pt; color: #216557; letter-spacing: .08em; margin: 0 0 4mm; }
h1 { font-size: 89pt; line-height: 1.07; color: #075f51; margin: 0 0 6mm; font-weight: 700; }
.subtitle { color:#355c50; font-size: 29pt; margin: 0; }
.identity { border: 2mm solid #075f51; border-radius: 4mm; padding: 10mm 12mm; align-self: center; }
.identity strong { display: block; font-size: 31pt; color: #075f51; }
.identity span { display: block; font-size: 19pt; color: #446458; margin-top: 4mm; }
.rule { height: 2mm; background: #075f51; flex: none; }
.question { border-left: 4mm solid #075f51; background: #e7f0eb; padding: 7mm 11mm; display:flex; gap:10mm; align-items:center; min-height: 65mm; }
.question b { color:#075f51; font-size: 24pt; min-width: 113mm; }
.question span { font-size: 25pt; line-height: 1.35; }
.metric-row { display:grid; grid-template-columns:repeat(4,1fr); border-block: 1.2mm solid #075f51; min-height: 84mm; }
.metric { padding: 9mm 11mm 7mm; border-right: 0.5mm solid #9db8ad; }
.metric:first-child { padding-left:0; }
.metric:last-child { border:0; }
.metric strong { display:block; color:#075f51; font-size:48pt; line-height:1.05; }
.metric span { display:block; font-size:19pt; margin-top:4mm; color:#38534a; }
.method { min-height: 111mm; }
.section-kicker { color:#075f51; font-size:24pt; margin:0 0 5mm; font-weight:700; }
.steps { display:grid; grid-template-columns:repeat(5,1fr); gap:3mm; }
.step { border:1.1mm solid #075f51; border-radius:3mm; padding:7mm 6mm; min-height:68mm; position:relative; }
.step:not(:last-child)::after { content:"›"; position:absolute; right:-5.2mm; top:19mm; z-index:2; background:white; padding-inline:1.5mm; color:#075f51; font-size:31pt; }
.step .no { color:#719b88; font-size:17pt; display:block; }
.step strong { color:#075f51; font-size:23pt; display:block; margin:3mm 0; }
.step small { color:#4c6259; font-size:17pt; display:block; line-height:1.22; }
.step:last-child { background:#e7f0eb; }
.columns { display:grid; grid-template-columns:1fr 1fr; gap:14mm; flex:1; min-height:0; background:linear-gradient(to right, transparent calc(50% - .5mm), #075f51 calc(50% - .5mm), #075f51 calc(50% + .5mm), transparent calc(50% + .5mm)); }
.column { display:flex; flex-direction:column; gap:11mm; min-height:0; }
.panel { border-top:2mm solid #075f51; padding-top:6mm; min-height:0; flex:1; display:flex; flex-direction:column; }
.panel h2 { margin:0 0 4mm; font-size:32pt; line-height:1.12; color:#075f51; }
.panel .lead { margin:0 0 4mm; font-size:22pt; line-height:1.3; }
.panel svg { width:100%; display:block; min-height:0; flex:1; }
.panel .insight { margin:3mm 0 0; color:#254c40; font-size:20pt; line-height:1.26; }
.panel .insight b { color:#075f51; }
.panel .caution { font-size:17pt; color:#5a685f; margin-top:2mm; }
.svg-title { fill:#075f51; font: bold 20px "DFKai-SB", "標楷體", serif; }
svg .axis-label, svg .value-label, svg .legend, svg .chart-foot, svg .tick { font-family:"DFKai-SB","標楷體",serif; fill:#25453b; }
svg .axis-label { font-size:20px; }
svg .value-label { font-size:19px; font-weight:bold; }
svg .legend { font-size:20px; }
svg .chart-foot { font-size:17px; }
svg .tick { font-size:17px; }
svg .axis { stroke:#49675c; stroke-width:2; }
svg .gridline { stroke:#dce9e1; stroke-width:1.4; }
.result-banner { background:#075f51; color:#fff; min-height:80mm; display:grid; grid-template-columns:150mm 1fr; align-items:center; gap:12mm; padding:10mm 14mm; }
.result-banner strong { font-size:30pt; line-height:1.14; }
.result-banner span { font-size:25pt; line-height:1.3; }
.bottom { display:grid; grid-template-columns:1fr 177mm; gap:20mm; min-height:74mm; border-top:1mm solid #a8c2b5; padding-top:7mm; }
.bottom h2 { font-size:23pt; margin:0 0 3mm; color:#075f51; }
.bottom p { font-size:18pt; line-height:1.25; margin:0 0 2mm; color:#40544b; }
.demo { border-left:1mm solid #a8c2b5; padding-left:9mm; }
.demo a { color:#075f51; font-size:17pt; overflow-wrap:anywhere; }
@media screen { body { padding:22px; } .poster { box-shadow:0 8px 45px #1a392c30; } }
@media print { html,body { width:900mm; height:1200mm; background:white; } .poster { margin:0; zoom:1!important; box-shadow:none; print-color-adjust:exact; -webkit-print-color-adjust:exact; } }
"""


HTML = r"""<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>大稻埕煙火人流與捷運班次研究海報</title><style>__STYLE__</style></head>
<body><main class="poster">
  <header class="masthead">
    <div><p class="eyebrow">統計實務研究專題 · 研究成果海報</p><h1>煙火散場，人流如何到站？</h1><p class="subtitle">從逐時預測、分鐘候車，到捷運班次的成本與等待取捨</p></div>
    <div class="identity"><strong>大稻埕 × 北捷</strong><span>北門為候車焦點；四站提供人流與轉乘脈絡</span></div>
  </header>
  <div class="rule"></div>
  <section class="question"><b>研究摘要</b><span>本研究以四站逐時人流與活動資料預測北門散場需求，再以分鐘到達情境及列車載客模擬，評估候車風險與班次調整的成本取捨。</span></section>
  <section class="metric-row" aria-label="研究資料與關鍵結果">
    <div class="metric"><strong>21 場</strong><span>歷史活動樣本</span></div>
    <div class="metric"><strong>4 站</strong><span>北門、大橋頭、雙連、民權西路</span></div>
    <div class="metric"><strong>440</strong><span>北門九場預測 MAE<br>人次／小時格</span></div>
    <div class="metric"><strong>3.89 → 2.90</strong><span>八場 λ＝1 情境<br>綠線模擬旅次平均候車（分）</span></div>
  </section>
  <section class="method"><h2 class="section-kicker">研究方法｜從逐時預測到分鐘候車與班表比較</h2><div class="steps">
    <div class="step"><span class="no">01 / 資料</span><strong>活動與 OD</strong><small>四站、時段、一般日基準；官方班表</small></div>
    <div class="step"><span class="no">02 / 預測</span><strong>逐時人流</strong><small>四站訓練 XGBoost；逐年向前驗證</small></div>
    <div class="step"><span class="no">03 / 情境</span><strong>拆到分鐘</strong><small>均勻、寬峰、集中峰；小時總量不變</small></div>
    <div class="step"><span class="no">04 / 候車</span><strong>列車批次載客</strong><small>方向、空位、站內步行與跨班滯留</small></div>
    <div class="step"><span class="no">05 / 決策</span><strong>班表取捨</strong><small>18–23 時增、減、移時；比較成本與等待</small></div>
  </div></section>
  <div class="columns">
    <div class="column">
      <section class="panel"><h2>01　逐時預測：平均誤差下降，尖峰仍有風險</h2><p class="lead">九場北門活動、54 個時段，按年度向前回顧比較。</p>
        __FORECAST__
        <p class="insight"><b>散場加權 XGBoost：</b>MAE 由 474 降至 440（約 −7.1%）。但 2024/8/10 尖峰仍低估約 2,742 人次。</p>
        <p class="caution">輸入以活動前一天可得為設計原則；歷史發布時間尚未全面核實。</p>
      </section>
      <section class="panel"><h2>02　同一小時人數，不同分鐘到達</h2><p class="lead">公開資料最細到小時；分鐘曲線是壓力情境，並非實測。</p>
        __ARRIVAL__
        <p class="insight">每分鐘人數＝逐時預測 × 分鐘權重；<b>每條曲線的 60 分鐘權重總和皆為 1</b>。另假設進站至月台需 5 分鐘。</p>
      </section>
    </div>
    <div class="column">
      <section class="panel"><h2>03　人潮集中，可能跨過不只一班列車</h2><p class="lead">2024/8/10 北門案例；假設每班到站時仍有 1,110 個可載空間。隊伍依「前一分鐘滯留＋到達−上車」逐分鐘更新。</p>
        __QUEUE__
        <p class="insight"><b>最擁擠方向的最大隊伍：</b>均勻 557、寬峰 764、集中峰 2,373 人；集中峰平均候車 5.36 分。</p>
        <p class="caution">圖為情境模擬，不是活動當天的月台實測。</p>
      </section>
      <section class="panel"><h2>04　較短候車，需要看增加多少成本</h2><p class="lead">八場活動合計；比較原班表與有限候選方案。目標＝營運成本＋λ × (196／60) × 候車人分鐘。</p>
        __DISPATCH__
        <p class="insight"><b>λ＝1（研究設定）：</b>新增 455、取消 0、移時 622 班；可變營運支出增加約 218.7 萬元，綠線相關模擬旅次平均候車 3.895 → 2.901 分。</p>
        <p class="caution">班表比較以 OD 逐站推估列車空位，與上圖固定 1,110 人空位的敏感度情境不同。平均涵蓋 17–23 時及一般旅客；λ 未從真實決策學得，有限搜尋未證明全域最優。</p>
      </section>
    </div>
  </div>
  <section class="result-banner"><strong>討論與結論</strong><span>加權模型的北門 MAE 為 440 人次／小時格，尖峰低估仍待改善。模擬顯示，集中到站會放大滯留；縮短候車也可能增加營運支出。因此班表評估須同時呈現等待、成本與資料假設。</span></section>
  <footer class="bottom"><div><h2>資料、方法與限制</h2><p>資料：臺北市資料大平臺北捷分時 OD、活動資料；臺北捷運官方班表。方法：Chen &amp; Guestrin（2016，XGBoost）；Santanam 等（2021，活動疏運模擬）。</p><p>以 2026 一般班表作研究基準。分鐘到達、車上載量、備車與折返尚未實測或完整校準；2 分鐘班距、196 元／時候車價值與 λ 均為研究假設。結果不可直接作為營運命令。</p></div>
    <div class="demo"><h2>完整方法與互動展示</h2><p><a href="https://shu-ming0808.github.io/Statistical-Practice-final/">shu-ming0808.github.io/<br>Statistical-Practice-final/</a></p></div>
  </footer>
</main><script>
function fitPoster() {
  const poster = document.querySelector('.poster');
  if (window.matchMedia('print').matches) { poster.style.zoom = '1'; return; }
  poster.style.zoom = String(Math.min(1, (window.innerWidth - 44) / (900 / 25.4 * 96)));
}
window.addEventListener('resize', fitPoster);
window.addEventListener('load', fitPoster);
window.addEventListener('beforeprint', () => { document.querySelector('.poster').style.zoom = '1'; });
window.addEventListener('afterprint', fitPoster);
</script></body></html>"""


def main() -> None:
    html = (HTML.replace("__STYLE__", STYLE)
            .replace("__FORECAST__", forecast_chart())
            .replace("__ARRIVAL__", arrival_chart())
            .replace("__QUEUE__", queue_chart())
            .replace("__DISPATCH__", dispatch_chart()))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
