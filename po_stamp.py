"""
採購單蓋章工具（通用版）
Usage:
  python po_stamp.py extract <範本PDF路徑>   # 從你自己的範本 PDF 提取印章 → references/stamp.png
  python po_stamp.py stamp <xlsx/xls>        # 採購單/報價單 XLSX→PDF 並蓋章（自動判斷位置）
  python po_stamp.py stamp-pdf <pdf>         # 直接對現有 PDF 蓋章（自動判斷位置）
  python po_stamp.py preview <pdf>           # 顯示章的位置（在渲染圖上標記，用於除錯座標）

首次使用前必讀：
  1. 準備一份「已經蓋好章」的採購單或報價單 PDF 當範本。
  2. 打開該 PDF，量出印章所在的大致區域（PDF 座標，原點在左下角，單位 point），
     填入下方 STAMP_REGION_PDF，執行 extract 產生你自己的 references/stamp.png。
  3. 若章貼上去的位置不準，調整 STAMP_PO / STAMP_QUOTE 或 detect_stamp_place()
     的關鍵字（預設找「買方簽章」/「客戶簽章」，改成你範本上實際的簽章欄文字）。
"""

import sys
import os
import subprocess
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw

ROOT = Path(__file__).parent

# 印章圖存放位置（執行 extract 後產生，不建議進版控——印章圖等同實體大章，外流可被盜用蓋在偽造文件上）
STAMP_PNG = ROOT / "references" / "stamp.png"

# 從範本 PDF 提取印章的區域（PDF 座標系：原點左下，y 向上，單位 point）
# 下方為範例值，請依你自己範本上章的實際位置調整
STAMP_REGION_PDF = dict(x1=48, y1=30, x2=220, y2=230)

# 章貼到文件上的座標與尺寸（依你的印章實際尺寸與版面調整）
STAMP_PO    = dict(x=100, y=42, w=131, h=115)   # 採購單：買方簽章欄位置
STAMP_QUOTE = dict(x=416, y=27, w=131, h=115)   # 報價單：客戶簽章欄位置（fallback，找不到關鍵字時用）
STAMP_W, STAMP_H = STAMP_PO["w"], STAMP_PO["h"]

STAMP_PLACE_PDF = STAMP_PO  # preview 指令預設顯示採購單位置


def detect_stamp_place(pdf_path: Path, keyword: str) -> dict | None:
    """動態偵測簽章位置；三段式邏輯：有框置中→無框找表格底線→找不到關鍵字回傳 None"""
    import pdfplumber

    with pdfplumber.open(str(pdf_path)) as pdf:
        page = pdf.pages[0]
        ph = page.height
        pw = page.width

        sig_word = None
        best_bottom = -1
        for w in page.extract_words():
            if keyword in w["text"] and w["bottom"] > best_bottom:
                best_bottom = w["bottom"]
                sig_word = w
        if sig_word is None:
            for w in page.extract_words():
                if "簽章" in w["text"] and w["bottom"] > best_bottom:
                    best_bottom = w["bottom"]
                    sig_word = w
        if sig_word is None:
            return None

        text_x1 = sig_word["x1"]
        text_y_mid = (sig_word["top"] + sig_word["bottom"]) / 2

        nearby = [
            r for r in page.rects
            if (r["x0"] + r["x1"]) / 2 > text_x1 - 10
            and abs((r["top"] + r["bottom"]) / 2 - text_y_mid) < 60
            and (r["bottom"] - r["top"]) > 5
        ]
        if nearby:
            x_min = min(r["x0"] for r in nearby)
            x_max = max(r["x1"] for r in nearby)
            y_top = min(r["top"]    for r in nearby)
            y_bot = max(r["bottom"] for r in nearby)
            box_cx = (x_min + x_max) / 2
            box_cy_from_bottom = ph - (y_top + y_bot) / 2
            return dict(
                x=box_cx - STAMP_W / 2,
                y=box_cy_from_bottom - STAMP_H / 2,
                w=STAMP_W, h=STAMP_H,
            )

        keyword_top = sig_word["top"]
        table_lines_above = [
            r for r in page.rects
            if (r["bottom"] - r["top"]) < 3
            and r["bottom"] < keyword_top
            and (r["x1"] - r["x0"]) > 100
        ]
        if table_lines_above:
            nearest = max(table_lines_above, key=lambda r: r["bottom"])
            table_line_y_pdf = ph - nearest["bottom"]
        else:
            table_line_y_pdf = ph - keyword_top

        page_bottom_margin = 20
        stamp_y = page_bottom_margin
        stamp_x = sig_word["x1"] + 5

        return dict(
            x=stamp_x,
            y=stamp_y,
            w=STAMP_W, h=STAMP_H,
        )


def get_stamp_place(filename: str, pdf_path: Path = None) -> dict:
    """採購單找「買方簽章」、報價單找「客戶簽章」，動態置中；找不到用 fallback"""
    is_quote = "報價單" in filename
    keyword  = "客戶簽章" if is_quote else "買方簽章"
    fallback = STAMP_QUOTE if is_quote else STAMP_PO

    if pdf_path and pdf_path.exists():
        place = detect_stamp_place(pdf_path, keyword)
        if place:
            return place
    return fallback


RENDER_DPI = 300
PPP = RENDER_DPI / 72  # pixels per point


def pdf_to_pil(pdf_path: Path, page_idx=0) -> Image.Image:
    doc = pdfium.PdfDocument(str(pdf_path))
    page = doc[page_idx]
    bitmap = page.render(scale=PPP, rotation=0)
    img = bitmap.to_pil()
    doc.close()
    return img


def pdf_coords_to_pix(pdf_w_pts, pdf_h_pts, x1, y1, x2, y2):
    """PDF 座標（左下原點）→ PIL 像素座標（左上原點）"""
    px_w = int(pdf_w_pts * PPP)
    px_h = int(pdf_h_pts * PPP)
    l = int(x1 * PPP)
    r = int(x2 * PPP)
    t = px_h - int(y2 * PPP)
    b = px_h - int(y1 * PPP)
    return l, t, r, b


def extract_stamp(reference_pdf_str: str):
    """從你指定的範本 PDF 提取印章，去白底，存為 PNG（含透明度）"""
    reference_pdf = Path(reference_pdf_str)
    if not reference_pdf.exists():
        raise FileNotFoundError(f"找不到範本 PDF：{reference_pdf}")

    print(f"讀取範本：{reference_pdf.name}")
    doc = pdfium.PdfDocument(str(reference_pdf))
    page = doc[0]
    pdf_w, pdf_h = page.get_width(), page.get_height()
    doc.close()

    img = pdf_to_pil(reference_pdf)
    r = STAMP_REGION_PDF
    l, t, right, b = pdf_coords_to_pix(pdf_w, pdf_h, r["x1"], r["y1"], r["x2"], r["y2"])
    crop = img.crop((l, t, right, b)).convert("RGBA")

    import numpy as np
    arr = np.array(crop)
    brightness = arr[:, :, :3].mean(axis=2)
    arr[:, :, 3] = np.where(brightness > 230, 0, 255).astype(np.uint8)
    crop = Image.fromarray(arr)

    STAMP_PNG.parent.mkdir(parents=True, exist_ok=True)
    crop.save(str(STAMP_PNG))
    print(f"章圖已存至：{STAMP_PNG}")
    print(f"尺寸：{crop.size[0]}x{crop.size[1]} px（{PPP:.2f}px/pt，{RENDER_DPI}DPI）")
    print("若截出的區域不準，請調整 STAMP_REGION_PDF 後重新執行 extract。")


def preview_stamp_position(pdf_path: Path):
    """在渲染圖上標記章的放置位置，方便確認座標"""
    doc = pdfium.PdfDocument(str(pdf_path))
    page = doc[0]
    pdf_w, pdf_h = page.get_width(), page.get_height()
    doc.close()

    img = pdf_to_pil(pdf_path).convert("RGBA")
    p = STAMP_PLACE_PDF
    l, t, right, b = pdf_coords_to_pix(pdf_w, pdf_h, p["x"], p["y"], p["x"]+p["w"], p["y"]+p["h"])

    draw = ImageDraw.Draw(img)
    draw.rectangle([l, t, right, b], outline="red", width=4)

    out = ROOT / "stamp_preview.png"
    img.convert("RGB").save(str(out))
    print(f"預覽圖：{out}")


def xlsx_to_pdf(xlsx_path: Path, pdf_path: Path):
    """透過 Excel COM 將 XLSX 匯出為 PDF（需 Windows + 已安裝 Excel）"""
    ps = f"""
$excel = New-Object -ComObject Excel.Application
$excel.Visible = $false
$excel.DisplayAlerts = $false
$wb = $excel.Workbooks.Open('{str(xlsx_path).replace("'", "''")}')
$wb.ExportAsFixedFormat(0, '{str(pdf_path).replace("'", "''")}')
$wb.Close($false)
$excel.Quit()
[System.Runtime.InteropServices.Marshal]::ReleaseComObject($excel) | Out-Null
"""
    result = subprocess.run(
        ["powershell", "-NonInteractive", "-Command", ps],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"Excel 轉 PDF 失敗：{result.stderr}")


def add_stamp_to_pdf(pdf_path: Path, output_path: Path, stamp_place: dict = None):
    """將印章貼到 PDF（向量文字保留，只疊章圖）"""
    if not STAMP_PNG.exists():
        raise FileNotFoundError(f"找不到章圖，請先執行 extract 產生你自己的印章圖：{STAMP_PNG}")
    if stamp_place is None:
        stamp_place = get_stamp_place(pdf_path.name, pdf_path)

    stamp_pil = Image.open(str(STAMP_PNG)).convert("RGBA")

    doc = pdfium.PdfDocument(str(pdf_path))
    page = doc[0]

    p = stamp_place
    img_obj = pdfium.PdfImage.new(doc)
    bitmap = pdfium.PdfBitmap.from_pil(stamp_pil)
    img_obj.set_bitmap(bitmap)
    img_obj.set_matrix(pdfium.PdfMatrix(p["w"], 0, 0, p["h"], p["x"], p["y"]))
    page.insert_obj(img_obj)
    page.gen_content()

    doc.save(str(output_path))
    doc.close()
    print(f"已蓋章：{output_path.name}")


def stamp_excel(xlsx_path_str: str):
    """XLSX/XLS → PDF + 蓋章，輸出至同一資料夾"""
    import tempfile
    xlsx = Path(xlsx_path_str)
    if not xlsx.exists():
        raise FileNotFoundError(f"找不到檔案：{xlsx}")

    pdf_out = xlsx.parent / (xlsx.stem + "【蓋章】.pdf")
    is_quote = "報價單" in xlsx.name

    with tempfile.TemporaryDirectory() as tmp_dir:
        pdf_tmp = Path(tmp_dir) / "po_tmp.pdf"
        print(f"1. Excel → PDF：{xlsx.name}")
        xlsx_to_pdf(xlsx.resolve(), pdf_tmp)
        place = get_stamp_place(xlsx.name, pdf_tmp)
        print(f"2. 蓋章（{'報價單' if is_quote else '採購單'}位置）…")
        add_stamp_to_pdf(pdf_tmp, pdf_out, place)

    print(f"完成：{pdf_out.name}")


def stamp_pdf_direct(pdf_path_str: str):
    """直接對現有 PDF 蓋章（輸出為【蓋章】.pdf，不覆寫原檔）"""
    src = Path(pdf_path_str)
    if not src.exists():
        raise FileNotFoundError(f"找不到 PDF：{src}")

    dst = src.parent / (src.stem + "【蓋章】.pdf")
    is_quote = "報價單" in src.name
    place = get_stamp_place(src.name, src)
    print(f"蓋章（{'報價單' if is_quote else '採購單'}位置）：{src.name}")
    add_stamp_to_pdf(src, dst, place)
    print(f"完成：{dst.name}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"

    if cmd == "extract":
        if len(sys.argv) < 3:
            print("用法：python po_stamp.py extract <範本PDF路徑>")
            sys.exit(1)
        extract_stamp(sys.argv[2])
    elif cmd == "preview":
        if len(sys.argv) < 3:
            print("用法：python po_stamp.py preview <PDF路徑>")
            sys.exit(1)
        preview_stamp_position(Path(sys.argv[2]))
    elif cmd == "stamp":
        if len(sys.argv) < 3:
            print("用法：python po_stamp.py stamp <xlsx/xls路徑>")
            sys.exit(1)
        stamp_excel(sys.argv[2])
    elif cmd == "stamp-pdf":
        if len(sys.argv) < 3:
            print("用法：python po_stamp.py stamp-pdf <pdf路徑>")
            sys.exit(1)
        stamp_pdf_direct(sys.argv[2])
    else:
        print(__doc__)
