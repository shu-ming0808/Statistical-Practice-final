# 全站下一小時進站量

以已結束的逐時資料預測下一小時進站總量。依原專案活動表剔除 21 個實際施放日，日常時段仍可能有其他活動。BL 板橋與 Y 板橋先合併。2017–2023 年有 328 個訓練日，2024 年 7、8 月有 59 個驗證日。2026 年 9–11 月為 91 天歷史回測，曾在前期探索使用過，不能視為全新盲測。

## 怎麼看結果

* scores.csv 以相同的 119 站 × 1,730 個時點比較。本站模型每站每小時平均絕對誤差 61.46 人，加入全網降至 59.38，再加入距離加權的鄰站資訊降至 59.13。無向站對 59.52，有向站對 59.24。順序在站對比較中有幫助，未超越 59.13。station_mae.csv 列逐站誤差，moran.csv 檢查月平均對數殘差的空間群聚。
* patterns.csv 由訓練期各站最近八站的三小時視窗，挖掘長度二的有向模式。每方向每天至多支持一次，每個目標最多保留六組。association.csv 只看背景資料足夠的 171,808 筆，命中任一保留方向後，下一小時目標站偏高的比例是 4,011 / 12,768，即 31.41%。全體為 6.39%，提升度 4.92。這是偏高機率的比較，不能解讀為人次預測改善 4.92 倍。
* cutoff_checks.csv 在三個截止點遮去未來資料，重新計算鄰站和有向站對模型。example_18.csv 可查 11 月 30 日 18 時各站預測。
* ticks_by_day.csv、roundtrip.csv、stream.json 是串流負載實驗。逐筆時間為小時內模擬值。全季 91 天檢查逐時起迄站人次守恆，視窗與熱門站對實驗使用 11 月 30 日。

## 重跑

保留同層的「統計實務」資料夾，在「進階資料採礦期末專題」執行以下指令。先依專案說明備妥逐時資料。全季逐筆檔、模型和逐筆預測留在本機 tmp。

```sh
python -m pip install -r extension/requirements.txt
python extension/daily_ticks.py
python extension/daily_replay.py
python extension/daily_model.py
python extension/verify_daily.py
```

逐筆預設重建示範日。若已取得全季清理後的起迄站資料，執行 `python extension/daily_ticks.py --all` 後再執行 `python extension/audit_ticks.py`。

## 大稻埕煙火案例

另跑 `python extension/event_case.py`。僅取 2025–2026 夏季六個施放日的北門、大橋頭、雙連、民權西路，18–23 時共 144 筆，與原專案逐筆核對。fireworks_counts.csv 列出各站每小時偏高的場數。它描述這四站的活動時段，不能據此推論因果。

## 全站回放

完成模型回測後，從專題根目錄執行。以 GitHub Pages 的 [日常全站圖](https://shu-ming0808.github.io/Statistical-Practice-final/stations/daily/) 切換同一時點的五種模型，或在本機開啟 output/stations/daily/index.html。

```sh
python extension/view/prepare_daily.py
cd extension/view
npm ci
npm run build -- --daily
node test_daily.mjs
```
