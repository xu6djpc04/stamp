# 採購單蓋章工具（stamp）

把已確認的採購單／報價單 Excel 或 PDF，自動貼上印章並輸出蓋章後的 PDF。
給 Claude Code 當 skill 用（`SKILL.md`），也可以單獨當 CLI 工具跑。

## 安裝

```bash
pip install -r requirements.txt
```

需要 Windows + 已安裝 Excel（XLSX → PDF 這步靠 Excel COM 匯出；若只處理 PDF 則不需要）。

## 第一次使用：設定你自己的印章

這份工具**不含任何印章圖檔**——印章圖等同實體印鑑，外流可被直接盜用蓋在偽造文件上，
不該放進任何 git repo。請照以下步驟用你自己的範本產生：

1. 準備一份「已經蓋好章」的採購單或報價單 PDF 當範本。
2. `python po_stamp.py extract <範本PDF路徑>`
   → 產生 `references/stamp.png`（此檔已被 `.gitignore` 排除，不會被提交）。
3. 如果截出來的區域不準，打開 `po_stamp.py`，調整檔案開頭的 `STAMP_REGION_PDF`
   （PDF 座標，原點左下，單位 point）後重跑第 2 步。
4. `python po_stamp.py preview <任一PDF>` → 產生 `stamp_preview.png`，
   檢查紅框位置是否對上你範本的簽章欄，不對就調整 `STAMP_PO` / `STAMP_QUOTE`。

## 使用

```bash
# 採購單/報價單 xlsx → 轉 PDF + 蓋章
python po_stamp.py stamp "採購單.xlsx"

# 直接對現有 PDF 蓋章
python po_stamp.py stamp-pdf "採購單.pdf"
```

輸出檔會存在原檔同一資料夾，檔名加上「【蓋章】」。

程式會自動找頁面上的「買方簽章」（採購單）或「客戶簽章」（報價單）欄位並置中蓋章；
找不到關鍵字時，改用 `po_stamp.py` 內的 fallback 座標。若你的範本簽章欄用詞不同，
到 `get_stamp_place()` 改關鍵字即可。

## 當作 Claude Code skill 使用

把這個資料夾放到你專案的 `.claude/skills/stamp/` 底下即可，`SKILL.md` 有完整流程說明
（含執行前的確認步驟與紅線）。

## 紅線

- 蓋章前一定要先跟你的主管/需要負責的人確認過，蓋章後即視為正式文件
- 印章圖（`references/stamp.png`）不要進版控、不要傳給任何人或上傳到雲端
