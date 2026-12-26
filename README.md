# 臺北捷運人流研究

| [進階資料採礦期末專題](進階資料採礦期末專題/) | [統計實務](統計實務/) |
|---|---|
| [![市政府站逐時人流預測與全站地圖](進階資料採礦期末專題/docs/images/demo_daily.png)](https://shu-ming0808.github.io/Statistical-Practice-final/stations/daily/) | [![北門站煙火散場的列車與候車回放](統計實務/docs/images/demo_train_queue.png)](https://shu-ming0808.github.io/Statistical-Practice-final/) |
| **下一小時各站有多少人進站？** 比較本站、全網、鄰站與跨站順序的預測效果。 | **煙火散場時，怎麼安排班次？** 以四站人流估算北門候車情境，評估松山新店線班表。 |
| [119 站互動回放](https://shu-ming0808.github.io/Statistical-Practice-final/stations/daily/) · [研究方法與結果](進階資料採礦期末專題/#研究問題與資料) | [煙火列車模擬](https://shu-ming0808.github.io/Statistical-Practice-final/) · [班次決策](https://shu-ming0808.github.io/Statistical-Practice-final/#/research?tab=dispatch) |

*點選圖片可進入各自的網站。左圖以歷史逐時資料回測，右圖依指定的旅客到站情境和班表進行模擬。*

## 兩個研究怎麼使用捷運資料？

進階資料採礦用已結束的時段預測下一小時，排除已知的煙火施放日，再將四站煙火人流列為獨立案例。統計實務關心活動前能做的班表安排，依歷史活動預測當晚人流。兩邊的預測時間、樣本與評估目的不同，誤差不宜直接比較。

~~~mermaid
flowchart LR
    A["北捷逐時起迄站資料"] --> B["日常人流"]
    A --> C["大稻埕煙火活動"]
    B --> D["跨站序列與鄰站變化"]
    D --> E["119 站下一小時預測"]
    C --> F["四站需求與分鐘到站模擬"]
    F --> G["候車與班表方案比較"]
~~~

## 報告與重現

- **進階資料採礦**　[20 頁簡報（含 Holm 定理）](進階資料採礦期末專題/output/pdf/114225015_MRT_Beamer.pdf) · [逐頁講稿（7 張 A4，無縮圖）](進階資料採礦期末專題/output/pdf/114225015_MRT_20頁講稿_純文字.pdf) · [A4 研究報告](進階資料採礦期末專題/output/pdf/114225015_MRT_A4.pdf) · [Overleaf 原始檔（需自備 kaiu.ttf）](進階資料採礦期末專題/output/overleaf/114225015_MRT_Beamer_Source.zip) · [舊版逐頁講稿](進階資料採礦期末專題/output/pdf/114225015_MRT_講稿_三頁一張.pdf) · [重現分析](進階資料採礦期末專題/#重現與網站更新) · [分批版本](進階資料採礦期末專題/#課堂版分批紀錄)
- **統計實務**　[英文研究論文](統計實務/output/pdf/Dadaocheng_Metro_Demand_and_Timetable_Research_Manuscript.pdf) · [方法與重現](統計實務/process.md) · [預測與活動模擬班表](https://shu-ming0808.github.io/Statistical-Practice-final/#/research) · [前端與網站更新](統計實務/app/README.md)
- **前期版本**　[進階資料採礦原書面報告](進階資料採礦期末專題/output/pdf/114225015_進階資料採礦期末報告.pdf) · [XGBoost 與空間檢定](進階資料採礦期末專題/extension/) · [原版回放](https://shu-ming0808.github.io/Statistical-Practice-final/stations/) · [原版空間統計圖](https://shu-ming0808.github.io/Statistical-Practice-final/stations/#spatial) · [統計實務搬移前的版本](https://github.com/shu-ming0808/Statistical-Practice-final/tree/317ac2c)

請保留兩個專案的相對位置，各自在對應資料夾執行。進階資料採礦會讀取統計實務的活動日期及模型設定。
