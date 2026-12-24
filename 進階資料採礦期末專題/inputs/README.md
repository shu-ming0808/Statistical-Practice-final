# 資料來源與再利用

- 臺北大眾捷運股份有限公司，[臺北捷運各站分時進出量統計](https://data.taipei/dataset/detail?id=63f31c7e-7fc3-418b-bd82-b95158755b4d)。原始統計欄位為日期、時段、進站、出站、人次。按起站加總的值稱起站旅次數。官方採月更新，無法據此聲稱能即時取得上一小時數據。
- 臺北大眾捷運股份有限公司，[臺北捷運車站出入口座標](https://data.gov.tw/dataset/128428)。entrances.csv 是手邊 2026 年 8 月座標快照，CP950 編碼，計算出入口平均經緯度。定點座標也套用到早期月份，沒有還原每年的出口異動。
- 大稻埕煙火日期沿用[統計實務活動紀錄](../../統計實務/app/frontend/public/data/observations.json)中的 held 場次，僅供事後分組。

保留開放資料來源標示。以下資料皆為課堂專題彙整，由作者自行詮釋。

| 檔案 | 來源及用途 |
|---|---|
| old.parquet | 統計實務 17 份已清理的月份，先查驗既存檔案雜湊，再按來源日、小時及起站加總 |
| train_od.parquet | 僅 2024 年以前按起迄站加總的有向旅次，建網時再合併正反方向 |
| replay.parquet | 2025-08-30 非零 OD 時段量，用來產生合成 tick，沒有個資 |
| old.json | 原月檔雜湊、列數、重複值及人次清單 |

統計實務的原站名不擅自更動。每一來源時段用觀察到的迄站集合檢查起站是否有完整配對，若彙總後總人次有損失即停止。此方式不保證來源沒有漏掉整個站或時段。

## 時間外測試

new.parquet 是另取 2026 年 9、10、11 月的站點逐時加總。new.json 保留清理紀錄，202609.json、202610.json、202611.json 另列來源 URL、版本、長度、雜湊與校驗方式。取得來源前已提交[驗證規則](https://github.com/shu-ming0808/Statistical-Practice-final/commit/0eda853)。

三份檔案回傳的 Content-MD5 都與本機整檔不符，原因未知。固定 ETag 重新發送每段最多 4 MiB 的 Range 請求，共 221 段。每段都與伺服器該段 Content-MD5 一致，各月重組檔也與另一次整檔下載的 SHA-256 完全相同。三個月共 25,008,960 筆 OD，重複列、無效列與衝突鍵均為零。每月彙總總量與逐筆加總相符。這些檢查支持下載內容可重現，無法替上游的整檔標示差異背書。

已有彙總檔即可重跑模型。如需重建新月份，在專題目錄執行下列指令，另需約 5 GB 可用空間。舊 17 個月另可用 src/aggregate.py --stage old --stats 與本機統計實務原專案路徑，該路徑須含 data/interim/clean_od 及 results/preprocessing/monthly。

~~~sh
python src/fetch.py
python src/aggregate.py --stage new
~~~

若日後供應者替換月檔，需比對本次提交的檔案版本與雜湊，勿直接混用。
