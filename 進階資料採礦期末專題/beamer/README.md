# 臺北捷運全站人流預測與跨站序列探勘

[簡報](main.pdf)　[每三頁一張 A4 的講稿](../output/pdf/114225015_MRT_講稿_三頁一張.pdf)　[逐頁純文字講稿](講稿.md)　[全站回放](https://shu-ming0808.github.io/Statistical-Practice-final/stations/daily/)

18 頁，預計講述 11 分 30 秒，另留 30 秒換頁。以市政府站開場，從 119 站日常預測檢查順序的價值。第 4 頁為 Mermaid 工作流程，第 16 頁可開啟逐時回放。大稻埕煙火只在第 17 頁獨立討論周邊四站。離線播放時可略過網頁操作。

## 編譯

在 Overleaf 上傳壓縮檔，主文件指定 main.tex，編譯器選 XeLaTeX。所有圖檔已附上，不需要在 Overleaf 安裝 Mermaid。投影片使用 Madrid、4:3、10pt，左右邊界 8 mm。Windows 西文用 Arial、Times New Roman 和 Consolas，沒有 Windows 字型時使用 TeX Gyre 與 Latin Modern Mono。中文優先讀取 main.tex 同層的 kaiu.ttf，其次讀取 Windows 的標楷體。若兩處都沒有，改用隨附的[芫荽](https://github.com/ButTaiwan/iansui)字型，授權見 fonts/OFL.txt。投影片頁尾沿用 2026 年 12 月，日期可在 main.tex 的 date 指令更改。

在 beamer 目錄執行以下指令即可編譯本機版本。講稿會依頁碼讀取同目錄的 main.pdf。

~~~sh
xelatex main.tex
xelatex main.tex
xelatex handout.tex
xelatex handout.tex
~~~

在 Overleaf 編譯講稿時，請將主文件切換為 handout.tex。壓縮檔內的 print/slides.pdf 是講稿縮圖的備份來源。若修改過簡報，請以新版簡報 PDF 取代 print/slides.pdf，並確認頁碼相符。投影片本身不含講稿。

## 內容及資料

本版沿用曾探索過的月份，重算所有日常模型，排除 21 個實際施放日，並在訓練前合併板橋兩個代碼。[實驗設計](../extension/日常探勘設計.md) 和 [結果及重跑方式](../results/daily/README.md) 說明資料範圍。舊版報告及原網站的評估口徑不同，不可直接混用數值。

- 第 2、3、16 頁見 [市政府站與全站個案](../results/daily/example_18.csv)、[樣本](../results/daily/sample.csv) 及 [遮去未來後的核對](../results/daily/cutoff_checks.csv)。17 時指 17:00 至 18:00，該時段結束才預測 18:00 至 19:00。
- 第 5 至 7 頁見 [92 筆模擬刷卡](../results/daily/example_92.csv)、[逐時核對](../results/daily/roundtrip.csv) 和 [視窗與熱門站對](../results/daily/stream.json)。一筆旅次一個 tick，毫秒為合成時間，不能用來推論真實分鐘級的進站順序。
- 第 8 至 11 頁見 [偏高事件範例](../results/daily/sequence_example.csv)、[有向站對](../results/daily/patterns.csv) 及 [提升度](../results/daily/association.csv)。以三小時內的兩站前綴延伸實作，不涵蓋任意長度的 PrefixSpan 搜尋。
- 第 12 至 14 頁見 [同樣本模型比較](../results/daily/scores.csv)、[誤差差值](../results/daily/comparison.csv) 及 [逐站 MAE](../results/daily/station_mae.csv)。B 減去 C 的差值依序存入 picture/mrt-gains.dat。
- 第 15 頁用 [空間檢定](../results/daily/moran.csv) 與 [十月標準化殘差](../results/daily/october.csv)。預測時取 8 個鄰站按距離加權，檢定時取 5 個鄰站等權重。三個月份的全域檢定採 Bonferroni 校正。
- 第 17 頁只用 [四站六場](../results/daily/fireworks_four_stations.csv) 的 [逐時偏高場數](../results/daily/fireworks_counts.csv)。

## 重新製圖

[Mermaid 原始碼](picture/mrt-workflow.mmd) 與圖檔均已附上。在本目錄安裝 mermaid@11 和 playwright-core@1.56.1，再執行 node render.mjs 即可重繪。程式從 output/stations/index.html 讀取路網座標，套用 results/daily 下的十月資料，檢查站名對應及 Moran 斜率。預設使用 Windows 的 Google Chrome，也可以用 CHROME_PATH 指定瀏覽器。
