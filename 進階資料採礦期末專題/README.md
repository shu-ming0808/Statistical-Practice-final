# 臺北捷運全站人流預測與跨站序列探勘

[![市政府站逐時回放，地圖可切換 119 站及五種模型](docs/images/demo_daily.png)](https://shu-ming0808.github.io/Statistical-Practice-final/stations/daily/)

*點圖開啟回放。2026 年 11 月 30 日，市政府站在 17–18 時有 6,276 人次進站。模型 C 預測下一小時有 10,241 人次，實際為 10,272 人次，少估 31 人次。*

**串流與預測整合版**　[22 頁簡報](output/pdf/114225015_MRT_Lossy_Beamer.pdf) · [逐頁講稿（7 張 A4）](output/pdf/114225015_MRT_Lossy_講稿.pdf) · [Beamer 原稿](report/daily/stream_beamer.tex) · [Overleaf 專案（需自備 kaiu.ttf）](output/overleaf/114225015_MRT_Lossy_Overleaf.zip) · [補回與等效檢定](results/stream_forecast/)

[119 站互動地圖](https://shu-ming0808.github.io/Statistical-Practice-final/stations/daily/) · [20 頁簡報（含 Holm 定理）](output/pdf/114225015_MRT_Beamer.pdf) · [逐頁講稿（7 張 A4，無縮圖）](output/pdf/114225015_MRT_20頁講稿_純文字.pdf) · [完整 Beamer 原稿](report/daily/beamer.tex) · [Overleaf 原始檔（需自備 kaiu.ttf）](output/overleaf/114225015_MRT_Beamer_Source.zip) · [分析結果](results/daily/) · [分批版本](#課堂版分批紀錄)

[A4 研究報告](output/pdf/114225015_MRT_A4.pdf) · [XeLaTeX 原稿](report/daily/main.tex) · [七項配對檢定](results/benchmark/) · [簡報插圖與頁碼](report/daily/README.txt)

舊版資料　[18 頁簡報](beamer/main.pdf) · [舊版逐頁講稿](output/pdf/114225015_MRT_講稿_三頁一張.pdf) · [舊版 Overleaf 專案](output/overleaf/114225015_MRT_Overleaf.zip)

## 研究問題與資料

下午六點，想預測市政府站下一小時會有多少人進站。除了本站的人流，知道附近哪幾站比平常忙、哪一站先出現人潮，能估得更準嗎？

在 119 站的秋季回測中，**本站歷史、全網變化和最近 8 站的人流**合用時，平均每站每小時相差 **59.13 人次**。特定跨站順序確實常伴隨下一小時人流偏高，但再把站對和方向加進模型，誤差為 59.24 人次。

- **預測單位**　將同一小時、同一進站站點前往各目的站的旅次加總。先合併 BL 板橋與 Y 板橋，再用當天已結束的時段預測下一個連續小時。時段中斷或跨日就不接續。
- **日常範圍**　依[統計實務活動紀錄](../統計實務/app/frontend/public/data/observations.json)排除 21 個大稻埕煙火施放日，包含訓練、歷史基準及序列篩選。其他大型活動仍可能出現在日常資料中。
- **資料限制**　公開起迄站（OD）資料按月發布。網站用過去的資料重播當時可計算的預測，無法顯示現場刷卡情況。秋季月份曾用於前期探索，結果還需要新月份驗證。

| 用途 | 觀測期間 | 可用天數 | 站數 | 站點與時段組合 |
|---|---|---:|---:|---:|
| 挑選序列、訓練模型 | 2017–2023 年有資料的日期 | 328 | 118 | 706,388 |
| 驗證模型 | 2024 年 7–8 月 | 59 | 118 | 132,278 |
| 全站回測 | 2026 年 9–11 月 | 91 | 119 | 205,870 |

秋季共有 1,730 個預測時點，每次估計 119 站。廣慈／奉天宮在訓練期沒有觀測值，後來可用近期人流與共用模型預測，沒有替它補造歷史站對。[樣本統計](results/daily/sample.csv) · [實驗設計](extension/日常探勘設計.md) · [資料來源與校驗](inputs/)

~~~mermaid
flowchart LR
    A["逐時起迄站人次"] --> B["模擬逐筆進站"]
    B --> C["滑動視窗與熱門站對"]
    C --> D["比較容量與計數誤差"]
    C --> L["按起站補回清表扣減量"]
    L --> M["固定模型 C 檢查預測是否等效"]
    H --> M
    A --> E["各站逐時人流"]
    E --> F["找出先後偏高的站對"]
    E --> G["本站、全網與鄰站變化"]
    F --> H["比較五種 XGBoost 模型"]
    G --> H
    H --> I["檢查逐站誤差與空間群聚"]
~~~

## 逐筆進站模擬與串流處理

### 從一小時的總數產生逐筆事件

11 月 30 日 17–18 時，北門到西門共有 92 趟旅次。保留這 92 趟的起站、迄站與原始時段，為每一趟獨立抽出一個毫秒偏移量，再把全日所有站對依模擬時間排序。同一毫秒有多筆時隨機決定順序。

$$
U_i \sim \operatorname{Uniform}\{0,1,\ldots,3599999\}, \qquad T_i=t_h+U_i\,\mathrm{ms}.
$$

$t_h$ 是該小時的起點。以第一筆為例，17:00 加上 126,228 毫秒，得到 17:02:06.228。程式用固定值 114225015 和日期設定亂數種子，能重建相同的回放。

全季 **197,539,933 筆模擬旅次**加回 25,008,960 個原始 OD 時段後，逐格人次全數吻合。這項檢查只保證總量一致。原始資料無法還原分鐘內的尖峰或旅客刷卡順序，因此序列挖掘和原始模型比較採用實際逐時資料。另以模擬旅次重建逐時輸入，固定模型 C，所有版本均以實際人次評分。

[模擬程式](extension/daily_ticks.py) · [北門到西門的 92 筆範例](results/daily/example_92.csv) · [每日筆數](results/daily/ticks_by_day.csv) · [逐格核對](results/daily/roundtrip.csv)

### 滑動視窗與 Lossy Counting

假如每分鐘只需回答「過去一小時有幾人進站」，還要保存每一筆時間嗎？用 11 月 30 日的 2,300,162 筆模擬旅次測試。逐筆更新後先以獨立算法核對，再比較 1,142 個完整視窗、119 站共 135,898 次整分鐘查詢。

| 近 60 分鐘的保存方式 | 數值陣列峰值（bytes） | 平均絕對誤差（人次） |
|---|---:|---:|
| 保留逐筆時間與站碼 | 1,647,050 | 0.00 |
| **每分鐘合計** | **29,036** | **0.00** |
| 按 1、5、15 分鐘分層合計 | 10,472 | 4.07 |

**每分鐘合計節省 98.24% 的數值陣列容量**，這批整分鐘查詢的答案全部一致。這個比例不包含整個程式的記憶體，也不能推廣到任意秒數的查詢。

要找占全天旅次至少 0.1% 的熱門起迄站對，採用課堂的簡化版 Lossy Counting。每筆旅次把該站對加一，每累積 $w$ 筆就將所有計數減一、刪除零值。為避免漏報，最後將篩選門檻從 $0.001N$ 調降為 $(0.001-1/w)N$，其中 $N$ 為全天旅次數。

| 計數方式 | 最多同時保存的站對 | 找回熱門站對 | 額外報出 |
|---|---:|---:|---:|
| 精確計數 | 12,769 | 72 / 72 | 0 |
| 每 5,000 筆清理 | 3,900 | 72 / 72 | 0 |
| 每 2,000 筆清理 | 1,916 | 72 / 72 | 4 |

清理得更頻繁可以再省空間，代價是多報四組。這裡的「站對」是一趟旅次的進站與出站。下一節的「站對」則是兩個先後出現人潮的進站站點。[逐筆回放](extension/daily_replay.py) · [視窗與計數實作](src/stream.py) · [完整結果](results/daily/stream.json)

### 用站對表重建輸入，還能估準嗎？

每 5,000 筆清理一次，11 月 30 日的站對尖峰數少了 69.46%。只替換當日輸入，每站每小時的 MAE 增加 635.85 人次。連續回放 91 天，平均每日尖峰站對數降幅為 70.33%，直接使用剩餘數量使 MAE 從 59.13 增至 670.09。這個降幅只衡量站對表的非零鍵數。

每次清表時，按起站記住扣掉的人次。將整點站對總數的差加上該小時的扣減量，可精確還原進站量。若改用 12 位元記錄扣減量，MAE 僅多 0.0006 人次，校正後差異檢定 p = 0.82806。以 ±1 人次為示範界線，通過等效檢定（校正 p = 0.00004）。這項結果只適用於平均誤差，個別預測仍可能有落差。

[資源實測](results/stream_forecast/budget.md)　11 月 30 日回放中，12 位元補回比精確字典少用約 48% 的暖機後計數峰值配置量，耗時為 1.90 倍。整個程序的尖峰工作集增加 5.6%。固定大小的精確陣列更省。

[91 天回測與重跑方法](results/stream_forecast/) · [按起站補回](extension/repair_counts.py) · [配對檢定](extension/repair_forecast.py) · [市政府站比較圖](report/daily/picture/mrt-stream-city.pdf)

## 跨站序列探勘

### 哪些時段算人流偏高？

對每一站、每個小時，取前 14 天同一小時的進站人次中位數，平日和週末分開計算。至少有三筆歷史值才判斷。當進站人次達 50，且超過基準的 1.3 倍，就記為偏高事件。基準最低取 1。

例如 2025 年 7 月 11 日的中山站，21 時有 5,839 人次，約為平常的 1.20 倍。22 時只剩 5,395 人次，卻達平常的 1.56 倍。**絕對人次下降，相對於該時段的平常水準卻更高。**

### 如何選出「大橋頭 → 中山」？

以北門為目標站，從最近 8 站列出 28 組站對、56 個方向。借用 PrefixSpan 的前綴延伸概念，在同日連續三小時內找到第一站偏高後，只往後一或兩小時找第二站。同一小時的偏高站點視為集合，不強行排出先後。搜尋限於兩站序列。

訓練期每個方向一天最多計一次。每組保留支持天數較多的方向，至少要出現 8 天，每個目標站最多選 6 組。

| 北門附近的序列 | 正向支持天數 | 反向支持天數 |
|---|---:|---:|
| 大橋頭 → 中山 | 46 | 11 |
| 大橋頭 → 西門 | 35 | 14 |
| 大橋頭 → 雙連 | 34 | 10 |

7 月 11 日 21 時大橋頭偏高，22 時中山也偏高，符合第一組順序。北門 22 時已偏高，23 時仍偏高。這個例子也包含持續中的人潮，不能據此判定首次湧入的時間或旅客移動方向。[逐時範例](results/daily/sequence_example.csv) · [候選數](results/daily/candidates.csv) · [各站保留的方向](results/daily/patterns.csv)

### 命中順序後，下一小時有多常偏高？

在秋季回測中，取至少一組站對可判讀、目標站下一小時也有足夠背景資料的 171,808 筆觀測。正反向同時出現時，歸入第一組。

| 最近三小時的情形 | 可判讀筆數 | 下一小時偏高 | 組內偏高比例 |
|---|---:|---:|---:|
| 命中任一選定方向 | 12,768 | 4,011 | **31.41%** |
| 只命中反向 | 3,159 | 759 | 24.03% |
| 兩者都沒有 | 155,881 | 6,201 | 3.98% |
| 全部 | 171,808 | 10,971 | 6.39% |

$$
\mathrm{Lift}=\frac{4{,}011/12{,}768}{10{,}971/171{,}808}\approx 4.92
$$

命中選定方向時，下一小時偏高的比例為整體的 4.92 倍。若每次命中都發出警報，仍有約 69% 的警報落在未偏高的時段。要判斷知道順序能否把人數估得更準，還要比較下方五種模型。[條件比例與支持度](results/daily/association.csv)

![左圖比較不同序列條件下的偏高比例，右圖比較五種 XGBoost 的逐站逐時誤差](docs/images/sequence_and_prediction_en.svg)

*左圖只計能判斷偏高狀態的觀測。右圖使用全部 205,870 筆人次預測，平均絕對誤差越小越好。*

## 全站下一小時人流預測

### 模型與輸入特徵

每種設定都讓各站共用一個 XGBoost 模型，固定 400 棵樹、最大深度 7、學習率 0.05、最小子節點權重 50。模型學習實際人次和歷史基準各加一後的對數差，再轉回人次。歷史資料不足時，先採最近六筆可用的同類時段中位數，再以目前一小時人次補足。

- **本站**　最近三小時進站量、1／7／14 天前相同時段的人流、歷史基準和日曆資訊。
- **全網與鄰站**　先計算各站相對平常的變化。全網取其他站的平均。地理鄰站用出入口平均座標計算球面距離，取最近 8 站，依 $1/(0.1+d)$ 加權後正規化，$d$ 的單位為公里。
- **站對與方向**　先記錄兩站是否在不同小時先後偏高，任一方向都算。再加一組欄位，標記是否符合訓練期選出的方向。D 與 E 的差距反映方向提供的額外資訊。

[特徵計算](extension/panel.py) · [序列搜尋與模型比較](extension/daily_model.py) · [XGBoost 設定](extension/fit.py) · [三個時點遮去未來資料的核對](results/daily/cutoff_checks.csv)

### 模型比較結果

各欄在同一批站點與時段計分。MAE 是平均絕對誤差，RMSE 對較大的失誤給予較高權重，單位皆為每站每小時的人次。

| 模型 | 可用資訊 | 2024 夏季 MAE | 2026 秋季 MAE | 2026 秋季 RMSE |
|---|---|---:|---:|---:|
| 歷史基準 | 同站同時段的人流基準 | 92.66 | 115.88 | 357.66 |
| A | 本站 | 48.03 | 61.46 | 172.82 |
| B | A 加全網 | 47.58 | 59.38 | 167.25 |
| **C** | **B 加地理鄰站** | **47.25** | **59.13** | **166.41** |
| D | C 加站對，兩個方向皆可 | 47.53 | 59.52 | 167.49 |
| E | D 加選定方向 | 47.54 | 59.24 | 167.17 |

**C 在兩期的 MAE 都最低。** 秋季從 A 加入全網後，平均少錯 2.08 人次。從 B 加入鄰站後再少錯 0.25 人次。加入順序的 E 比 D 少錯 0.28 人次，卻比 C 多錯 0.11 人次。因此目前地圖預設使用 C，同一站、同一小時也可切換其餘四種模型。

以市政府站為例，11 月 30 日 18 時，A 估計 10,068 人次，少估 204 人次。C 只少估 31 人次。這一小時的改善幅度遠大於全季平均。[逐站案例](results/daily/example_18.csv) · [完整誤差表](results/daily/scores.csv) · [按週重抽的配對比較](results/daily/comparison.csv)

### 基準比較與檢定

採用和 C 相同的原始輸入欄位，Ridge 的 MAE 為 72.97，C 為 59.13。以七日區塊配對重抽，再對七項比較做 Holm 校正，C 相較 Ridge 平均少錯 13.84 人次（校正 p = 0.00014）。C 相較只用本站的 A 也有改善（校正 p = 0.01422）。只看從 B 加入地理鄰站的邊際差距，校正 p = 0.065，仍缺乏足夠證據。詳見[檢定與穩健性](results/benchmark/)及 [A4 報告第 8–9 頁](output/pdf/114225015_MRT_A4.pdf)。

## 哪些站受益？誤差還有空間群聚嗎？

![左圖為全站加入鄰站後的誤差改善量，右圖為十月各站與五個最近鄰站的 Moran 散布圖](docs/images/station_errors_en.svg)

左圖每條代表一站，數值為 B 的 MAE 減去 C 的 MAE。**85 站改善，34 站變差**。台北車站平均少錯 3.72 人次，西門反而多錯 1.34 人次。

右圖用模型 C 的逐時對數殘差，即實際人次加一取對數，再減去預測人次加一的對數。各站先取月平均，再以全網站點平均和標準差標準化。橫軸是本站，縱軸是最近 5 站的等權平均。預測特徵用 8 站距離加權，誤差檢定另用 5 站等權。

| 2026 年 | 全域 Moran’s I | 校正後 p 值 |
|---|---:|---:|
| 9 月 | 0.244 | 0.003 |
| 10 月 | 0.472 | 0.003 |
| 11 月 | 0.243 | 0.003 |

每月隨機打亂各站偏差 999 次，做雙尾檢定，再對三個月份做 Bonferroni 校正。相鄰站的誤差仍傾向同向，十月最明顯。這項全域檢定無法單獨指出哪一站或哪個活動造成群聚。[逐站 MAE](results/daily/station_mae.csv) · [十月散布圖資料](results/daily/october.csv) · [全域檢定](results/daily/moran.csv)

## 大稻埕煙火的四站案例

沿用[統計實務](../統計實務/)的北門、大橋頭、雙連與民權西路四站，只取 2025、2026 年夏季六個施放日的 18–23 時，共 144 筆。每格記錄六場中該站在這一小時有幾場偏高。

![大稻埕煙火六場中，四站在晚間六個時段的偏高場數](docs/images/fireworks_hours_en.svg)

20 時，北門和大橋頭六場都偏高，雙連只有兩場。到 21 時，雙連也達到六場，民權西路則有兩場。這裡描述四站的時段差異，沒有把煙火當晚的資料併入日常預測成績。[四站逐時觀測](results/daily/fireworks_four_stations.csv) · [各時段場數](results/daily/fireworks_counts.csv) · [案例核對程式](extension/event_case.py)

## 重現與網站更新

保留兩門課的資料夾在同一層，從 `進階資料採礦期末專題/` 執行。Git 已收錄逐時彙總檔和 11 月 30 日的 OD 範例，可直接重跑示範日、日常模型與四站案例。模型和逐筆資料留在本機 `tmp/`，不需把全季近兩億筆模擬旅次放到 GitHub。

~~~powershell
python -m pip install -r extension/requirements.txt
python extension/daily_ticks.py
python extension/daily_replay.py
python extension/daily_model.py
python extension/event_case.py
python extension/verify_daily.py
python scripts/render_readme_figures_en.py
~~~

只要重畫本頁的三張分析圖，安裝套件後直接執行最後一行即可。圖表由公開 CSV 產生，提供 SVG 與高解析度 PNG。頁首圖片取自實際網站。若要重建全季逐筆資料，先依[月檔說明](inputs/README.md)備妥三個月的清理檔，再執行 `python extension/daily_ticks.py --all` 和 `python extension/audit_ticks.py`。

### 更新互動回放

模型跑完後，匯出逐站預測並重建靜態頁面。網站使用 React 與 esbuild，瀏覽器測試預設使用 Windows 的 Chrome，其他安裝位置可設定 `CHROME_PATH`。

~~~powershell
python extension/view/prepare_daily.py
Push-Location extension/view
npm.cmd ci
npm.cmd run build -- --daily
node test_daily.mjs
Pop-Location
~~~

本機可直接開啟 [output/stations/daily/index.html](output/stations/daily/index.html)。把更新的 HTML 推到 main 後，[GitHub Pages 工作流程](../.github/workflows/pages.yml)會發布新版。[重現細節](results/daily/README.md) · [網站測試](extension/view/test_daily.mjs)

## 專案結構

~~~text
進階資料採礦期末專題/
├── README.md                 # 全站預測、方法與主要發現
├── inputs/                   # 逐時人次、示範日 OD、座標和校驗紀錄
├── src/                      # 資料清理、串流、空間統計與前期分析
├── extension/                # 日常模型、逐筆模擬、序列搜尋和核對
│   └── view/                 # React 地圖、資料匯出與測試
├── results/daily/            # 本頁的逐站誤差、序列與四站案例
├── docs/images/              # 網站截圖、SVG 與 PNG 圖表
├── scripts/                  # 從公開表格重畫圖表
├── beamer/                   # 投影片、講稿及 Mermaid 圖
├── output/                   # 網站、PDF 與 Overleaf 專案
├── report/                   # 前期書面報告原稿
├── tests/                    # 檢查程式
└── tmp/                      # 本機逐筆資料、模型及預測檔
~~~

## 詳細說明與參考資料

- [臺北捷運各站分時進出量](https://data.taipei/dataset/detail?id=63f31c7e-7fc3-418b-bd82-b95158755b4d) · [捷運車站出入口座標](https://data.gov.tw/dataset/128428) · [月檔版本與校驗差異](inputs/README.md)。秋季來源檔的整檔 MD5 與伺服器標示不一致，分段檢查通過，兩次下載的 SHA-256 相同。
- [日常實驗設計](extension/日常探勘設計.md) · [XGBoost 方法](https://arxiv.org/abs/1603.02754) · [20 頁簡報原稿](report/daily/beamer.tex) · [Mermaid 原始碼](report/daily/picture/mrt-process.mmd) · [編譯說明](report/daily/README.txt) · [新版文字講稿](report/daily/speech.md) · [講稿排版原檔](report/daily/speech.tex) · [舊版逐頁文字講稿](beamer/講稿.md)
- **前期分析**　[原期末報告 PDF](output/pdf/114225015_進階資料採礦期末報告.pdf) · [報告原稿](report/main.tex) · [原研究設計](研究設計.md) · [重現步驟](重現分析.md) · [延伸分析](extension/) · [原版逐時回放](https://shu-ming0808.github.io/Statistical-Practice-final/stations/) · [原版空間統計圖](https://shu-ming0808.github.io/Statistical-Practice-final/stations/#spatial)。舊版保留當時的樣本及模型設定，本頁的日常分析另外排除施放日，並在訓練前合併板橋，兩版分數不宜直接比較。

<details>
<summary>前期研究的結果表與檢查紀錄</summary>

| 項目 | 原始結果 |
|---|---|
| 模型與誤差 | [整體及逐月](results/scores.csv) · [配對差值](results/contrasts.csv) · [週區塊](results/weekly.csv) |
| 站點與活動 | [逐站 MAE](results/stations.csv) · [北門逐時案例](results/beimen.csv) · [尖峰和煙火分組](results/slices.csv) |
| 序列和規則 | [所選站對](results/patterns.json) · [逐時事件](results/beimen_windows.csv) · [條件比例](results/matched_rates.csv) · [隨機對照](results/placebo_seeds.csv) |
| 其他檢驗 | [Moran’s I](results/moran_all_stations.json) · [Poisson](results/poisson.json) · [串流](results/stream.json) |

</details>

### 課堂版分批紀錄

下列連結保留 18 頁簡報的歷程。新版 22 頁簡報與純文字講稿請使用頁首連結。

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

張書鳴　114225015　進階資料採礦期末專題
