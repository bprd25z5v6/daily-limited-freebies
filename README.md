# 🎁 每日限時免費

一個俾朋友一齊用嘅網頁 app：每日自動整理 App Store 同 Steam 嘅限時免費優惠，
分開 **🎁 永久領取**、**⏳ 免費試玩**、**🛒 內購限免** 三類，
每一項都標明香港拎唔拎到（✅ 香港拎到 / ⛔ 香港拎唔到 / ❓ 香港地區未確認）。

朋友只要開一條連結就睇到當日清單，仲可以加入手機主畫面，當 app 咁用。
清單每日香港時間朝早約 10:35 自動更新，唔使人手同步。

## 點運作？

```
每日 10:35 HKT
GitHub Actions 自動行 scripts/update_deals.py
        ↓  抓 App Store / Steam 最新限免，逐項查香港地區
生成新嘅 deals.json，commit 返上 GitHub
        ↓
GitHub Pages 即刻用新資料，朋友開連結就係今日清單
```

- **GitHub Pages**：GitHub 免費嘅網站托管。將項目入面嘅 `index.html` 變成公開網站，
  網址會係 `https://<你嘅帳戶名>.github.io/daily-limited-freebies/`。
- **GitHub Actions**：GitHub 免費嘅自動化工人。可以定時幫你行 script，
  唔使你開電腦，佢自己每日準時做嘢。
- 兩個都係免費，唔使俾錢、唔使自己租伺服器。

## 檔案一覽

| 檔案 | 做乜用 |
| --- | --- |
| `index.html` | 網頁 app 本身（畫面、分類、搜尋、標記已領）。所有 CSS/JS 都寫喺呢一個檔案入面 |
| `deals.json` | 當日清單資料。由 script 自動生成，**唔好人手改**，改咗第二日都會被覆寫 |
| `scripts/update_deals.py` | 更新 script：抓優惠、查香港地區、生成 `deals.json`。只用 Python 標準函式庫 |
| `.github/workflows/daily-update.yml` | 叫 GitHub Actions 每日 10:35 HKT 行上面個 script，有變化就 commit |

## 資料點嚟？

- **App Store**：由 [Grovetab](https://grovetab.com) 每日 deals 頁發現限免，
  再逐個用 Apple 嘅 iTunes Lookup 查香港 App Store 有冇上架、香港價錢係唔係免費。
  內購限免查唔到內購價，所以會標明「香港有上架；入 app 確認 $0 先好撳購買」。
- **Steam**：用 Steam 商店 API（香港區）搵免費週末試玩同 100% off 永久領取，
  再逐個確認香港商店價錢同係咪需要本體遊戲（DLC）。
- 來源冇講截止時間就唔會寫，唔會作時間出嚟。
- 任何一個來源出事，另一個來源嘅清單照出，網站唔會空白。

## 重要規則（唔好改走）

1. **列晒所有優惠**，包括香港拎唔到嘅——標明 ⛔，唔好 filter 走。
2. **永久領取 / 免費試玩 / 內購限免永遠分開**，唔好撈埋，費事混淆。
3. **每一項都要有香港狀態**。
4. **內購限免一定要提**：下載完唔夠，要開 app 入去撳埋 $0 購買，
   見到購買成功先算領取到；確認前睇清楚價錢係 HK$0。
5. 呢個項目只係**報告**優惠，唔會自動買、唔會自動下載、唔會自動領取任何嘢。

## 點改嘢？

- **改畫面 / 文字**：改 `index.html`，commit 上 GitHub 之後，Pages 幾分鐘內就會更新。
- **即刻更新清單**（唔等聽朝）：去 GitHub 項目頁 → **Actions** 分頁 →
  揀「每日更新限時免費清單」→ **Run workflow**。
- **喺自己電腦試 script**：`python3 scripts/update_deals.py`
  （可以加 `--date 2026-12-13` 查指定日期嘅 App Store 清單）。
- **改更新時間**：改 `.github/workflows/daily-update.yml` 入面嘅 cron。
  留意 GitHub 用 UTC，香港時間要減 8 小時（10:35 HKT = 02:35 UTC）。

## 學 GitHub 小筆記

- **Repository（項目）**：一個項目嘅資料夾，連埋佢嘅全部歷史紀錄。
  呢個網站就係一個 repository，公開嘅，任何人都可以睇到入面嘅檔案
  （所以唔好放密碼、token 入去）。
- **Commit（提交）**：儲存一個新版本，附一句說明改咗乜。
  每日自動更新清單嗰次，就係一個 commit；隨時可以翻睇之前任何一日嘅版本。
- **GitHub Pages**：將 repository 入面嘅網頁檔案免費變成公開網站。
  開啟方法：項目頁 → **Settings** → **Pages** → Source 揀 **Deploy from a branch** →
  Branch 揀 `main`、資料夾揀 `/ (root)` → Save。等一兩分鐘就有連結。
- **GitHub Actions**：定時或者有事發生時，自動幫你行指令嘅免費工人。
  呢度用嚟每日更新清單；行過嘅紀錄喺項目頁 **Actions** 分頁睇到，失敗會標紅。
- **Workflow（工作流程）**：俾 Actions 嘅工作清單，寫喺 `.github/workflows/` 入面，
  講明幾時行、行邊啲步驟。
