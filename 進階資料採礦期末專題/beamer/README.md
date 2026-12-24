# 臺北捷運跨站人流前兆與下一小時進站人次預測

[投影用簡報](main.pdf)　[三頁一張 A4 的講稿](../output/pdf/114225015_MRT_講稿_三頁一張.pdf)　[逐頁純文字講稿](講稿.md)

報告以 12 分鐘安排。共 18 頁，講述時間 11 分 30 秒，換頁及停頓保留 30 秒。第 4 頁是 Mermaid 流程圖，第 14 頁的地圖與散布圖取自本專案的空間統計頁。第 18 頁連結到逐時回放與空間統計，課堂離線播放不影響其他內容。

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

- 第 2、17 頁的北門逐時數值與煙火分組見 [beimen.csv](../results/beimen.csv) 和 [slices.csv](../results/slices.csv)。折線圖直接以 PGFPlots 繪製，保留六個時點。
- 第 3 至 5 頁的預測單位、時段與串流回放見 [研究設計](../研究設計.md) 及 [stream.json](../results/stream.json)。小時內的刷卡順序為模擬資料。
- 第 6 至 10 頁的序列與 HGB 來自 [逐時事件](../results/beimen_windows.csv)、[條件比例](../results/association.csv)、[模型表現](../results/scores.csv) 及 [主要比較](../results/contrasts.csv)。選定方向可與相反方向同時命中。僅在沒有選定方向時歸入反向組。
- 第 11 至 16 頁的全站預測沿用[延伸實驗](../extension/)。[分區表](../results/xgb/zone_tests.csv)中 all 列為 119 站的指標。先合併兩個板橋標籤，再計算 MAE。第 13 頁將 [sites.csv](../results/xgb/sites.csv) 的 system 減去 system_geo，按改善量排序，數值在 picture/mrt-gains.dat。圖用 PGFPlots 畫出。
- 第 14、15 頁採用 [Moran 全域結果](../results/xgb/residual_moran.csv)及[局部結果](../results/xgb/local_moran.csv)。預測時的 8 鄰站依距離加權，檢定時的 5 鄰站等權重。全域檢定與局部檢定的多重比較範圍不同。

## 重新製圖

Mermaid 原始碼在 [mrt-workflow.mmd](picture/mrt-workflow.mmd)。PDF 輸出供 XeLaTeX 嵌入，另附 PNG 以便快速預覽。若要從專案重建流程圖及空間圖，在本目錄安裝 mermaid@11 和 playwright-core@1.56.1，再執行 node render.mjs。此步驟需要相鄰的 output/stations/index.html。預設使用 Windows 的 Google Chrome，也可以用 CHROME_PATH 指定瀏覽器。
