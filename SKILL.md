---
name: stamp
description: >
  採購單蓋章（Stamp）。當使用者說「蓋章」「幫我蓋章」「可以蓋章了」「老闆確認了」
  「蓋印」，立即觸發。將已確認的採購單 Excel 或 PDF 蓋上印章，輸出加蓋章的 PDF。
  必須先確認使用者已獲主管同意再執行，因為蓋章後即為正式文件。
---

# 採購單蓋章 Skill（/stamp）

## 重要原則

蓋章 = 正式文件，執行前**必須確認主管已同意**。

## 首次使用前的設定

1. 安裝依賴：`pip install -r requirements.txt`
2. 準備一份「已經蓋好章」的採購單或報價單 PDF 當範本。
3. 執行 `python po_stamp.py extract <範本PDF路徑>`，產生你自己的 `references/stamp.png`。
   - 若截出來的印章區域不準，打開 `po_stamp.py` 調整 `STAMP_REGION_PDF` 後重跑。
4. 執行 `python po_stamp.py preview <任一PDF>`，檢查 `STAMP_PO` / `STAMP_QUOTE`
   座標是否對得上你範本的簽章欄位置，不對就調整。
5. `references/stamp.png` 是你自己公司的實體印章圖，**不要進版控、不要外傳**——
   外流等同讓任何人都能拿去蓋在偽造文件上。

## Step 1：確認目標檔案

詢問或確認要蓋章的檔案路徑（xlsx 或 pdf）。
若使用者說「剛才那張」，從對話中找最近產出的採購單路徑。

## Step 2：告知計畫，等確認

輸出：
```
即將蓋章：[檔名]
輸出：[檔名【蓋章】.pdf]（存於同一資料夾）
確認執行嗎？
```

取得使用者明確同意（「好」「可以」「執行」）後才繼續。

## Step 3：執行蓋章

```bash
python po_stamp.py stamp "<xlsx或pdf路徑>"
```

若輸入為 PDF：
```bash
python po_stamp.py stamp-pdf "<pdf路徑>"
```

## Step 4：目視檢查

蓋章完成後立即執行，渲染首頁並自行確認：

```python
import pypdfium2 as pdfium
doc = pdfium.PdfDocument("<蓋章 PDF 路徑>")
doc[0].render(scale=150/72).to_pil().save("stamp_preview_check.png")
doc.close()
```

用 Read 工具讀取該預覽圖，確認：
- 章在簽章欄標籤右側、未蓋到標籤文字
- 章完整未被裁切
- 無其他異常

直接在對話框回報結果，不詢問使用者確認。

## Step 5：回報結果

告知輸出 PDF 完整路徑與目視檢查結論。

## 紅線

- 未獲使用者明確同意前不執行蓋章
- 不自動寄出或上傳，只產出 PDF
- 印章圖（`references/stamp.png`）不進版控、不上傳到任何 repo 或雲端——
  這是實體印鑑的圖檔，外流可被直接盜用蓋在偽造文件上
- 章的尺寸固定比例（預設 131×115pt），如需調整改 `po_stamp.py` 內常數
