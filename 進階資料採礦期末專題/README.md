# 臺北捷運跨站人流前兆與下一小時旅次量預測

張書鳴　114225015　進階資料採礦期末專題

## 全站日常預測與課堂簡報

[12 分鐘 Beamer 簡報](beamer/main.pdf) · [Overleaf 專案](output/overleaf/114225015_MRT_Overleaf.zip) · [三頁一張的 A4 講稿](output/pdf/114225015_MRT_講稿_三頁一張.pdf) · [可編輯檔](beamer/) · [119 站逐時回放](https://shu-ming0808.github.io/Statistical-Practice-final/stations/daily/)

前一小時結束後，如何預測臺北捷運每一站接下來一小時的進站量？以 2026 年 9 至 11 月 205,870 筆逐站預測比較五種 XGBoost 模型。本站加全網和附近 8 站的模型，平均每站每小時相差 **59.13 人次**。命中選定順序後，目標站下一小時偏高的比例為 31.41%，但把順序加進模型後，預測誤差仍有 59.24 人次。

本版將板橋兩個代碼先合併，排除 21 個已知施放日。六場煙火只有北門、大橋頭、雙連及民權西路四站進入個案比較。逐筆時間為模擬資料，只拿來測試串流處理。全站圖是歷史回放，公開資料按月更新。[實驗設計](extension/日常探勘設計.md) · [結果及重跑方式](results/daily/)

### 課堂版分批紀錄

下列連結開啟當時的完整版本。要取用配套的投影片、講稿與字型，請選最後一筆。

| 完成項目 | Git 版本 |
|---|---|
| 逐筆模擬、逐格核對與串流實驗 | [54d8fc6](https://github.com/shu-ming0808/Statistical-Practice-final/tree/54d8fc6c93d7e0d08fa6cfc64a720af2ea2979e3) |
| 日常全站預測、站對序列與空間檢定 | [69ce906](https://github.com/shu-ming0808/Statistical-Practice-final/tree/69ce906b0eda71d2f516efc11b942fccb55c22f3) |
| 煙火四站的獨立案例 | [789c57a](https://github.com/shu-ming0808/Statistical-Practice-final/tree/789c57a9e2a97d7e5ef4b45d7e73a193c7f6e0da) |
| 五種模型的互動回放 | [17de186](https://github.com/shu-ming0808/Statistical-Practice-final/tree/17de18646a8d40f64cd2d38f794e4dfa48d9a085) |
| Mermaid 流程與十月空間圖 | [e7b7f3b](https://github.com/shu-ming0808/Statistical-Practice-final/tree/e7b7f3b3a2d5682957ac2ab20a8ae0594035960f) |
| 18 頁 Beamer 簡報 | [e6c1670](https://github.com/shu-ming0808/Statistical-Practice-final/tree/e6c1670da8a52182bd488837f094e2bf7788e6cb) |
| 逐頁講稿與 6 張 A4 | [8c8c756](https://github.com/shu-ming0808/Statistical-Practice-final/tree/8c8c75630da7daf3b058006c8abb34edc3b5de3c) |
| Overleaf 整包 | [b28bb1e](https://github.com/shu-ming0808/Statistical-Practice-final/tree/b28bb1e852c9c0a5d2fa75a816911f188104eb24) |

## 前期研究與原始書面報告

下列分析保留當時的樣本、模型與研究問題。課堂版重新定義日常樣本，且曾在前期看過秋季資料，因此新版數字屬於探索性回測，兩版誤差不宜直接比較。

[原期末報告 PDF](output/pdf/114225015_進階資料採礦期末報告.pdf) · [可編輯原稿](report/main.tex) · [事先固定的研究設計](研究設計.md) · [程式重現](重現分析.md) · [資料及校驗紀錄](inputs/)

[XGBoost 全站回測與空間檢定](extension/) · [原版 119 站逐時回放](https://shu-ming0808.github.io/Statistical-Practice-final/stations/) · [空間統計互動圖](https://shu-ming0808.github.io/Statistical-Practice-final/stations/#spatial)

2025 年 8 月 30 日 20 時，北門記錄了 4,912 人次。下一小時有 10,251 人次，雙鄰站模型只估出 3,253。這個失敗案例讓我想問兩件事。知道其他站目前比平常忙多少，能不能改善下一小時預測？知道哪一站先變忙，還能多改善多少？

## 用新月份檢驗

2017 至 2023 年有觀測的月份訓練，2024 年暑假驗證。2025、2026 年暑假已參與專案開發，只作回顧。另取 2026 年 9 至 11 月作時間外測試，共 119 個起站標籤、91 天、205,870 筆預測。目標是同日下一個連續來源時段的起站 OD 旅次數。假設已看到當前小時資料，實際公開表按月更新。

| 預先指定的比較 | 秋季 MAE 變化 | 週區塊 97.5% 區間 | 改善站名 |
|---|---|---|---|
| 本站模型加入 OD 與地理鄰站 | 61.82 → 59.99 | [−3.085, −0.834] | 106 / 119 |
| 已有相同無序站對，再加入先後方向 | 59.86 → 59.77 | [−0.237, 0.056] | 63 / 119 |

- 鄰站使平均絕對誤差減少約 2.96%。情境不同時效果有別。北門六場煙火晚間的雙鄰站 MAE 為 1,501 人次，其他日期相同時段為 48 人次。
- 在能判定事件的樣本中，符合所選順序時下一小時偏高的比例為 31.47%，整體為 6.56%。順序能描述偏高情境，尚未證明能穩定改善人次預測。
- 全網平均加雙鄰站的秋季 MAE 為 59.16，為本批次比較中最低。這是次要分析，若依此改選上線模型，還要新資料確認。
- 7 個月的地理鄰近檢定中，3 個月通過多重比較門檻。空間聚集不能代替下一小時的預測檢驗。
- 合成資料只用來測試串流處理。1,989,714 筆事件在整分鐘查詢下，分鐘計數相較逐筆保留節省 97.27% 的數值容量且計數完全一致。

## 從結果追到程式

| 想查什麼 | 表格與紀錄 |
|---|---|
| 方法表現、信賴區間 | [整體及逐月比較](results/scores.csv) · [配對差值](results/contrasts.csv) · [週區塊](results/weekly.csv) |
| 站點與大型活動 | [逐站 MAE](results/stations.csv) · [北門逐時案例](results/beimen.csv) · [尖峰和煙火分組](results/slices.csv) |
| 序列和規則 | [所選站對](results/patterns.json) · [實際逐時事件](results/beimen_windows.csv) · [條件比例](results/matched_rates.csv) · [十組隨機對照](results/placebo_seeds.csv) |
| 其他檢驗 | [Moran's I](results/moran_all_stations.json) · [Poisson](results/poisson.json) · [串流](results/stream.json) |

原檔的時段無法直接還原刷卡秒數，資料也不提供個體移動路徑。三個秋季來源檔的整檔 MD5 和伺服器標示不同，逐段校驗通過且各月兩次下載的 SHA-256 相同，詳見[輸入紀錄](inputs/README.md)。
