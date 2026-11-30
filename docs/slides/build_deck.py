# -*- coding: utf-8 -*-
"""Build the HUST-templated deck from docs/UAV_OFFLOADING_PRESENTATION_DRAFT.md.
Result cells that are not measured yet show 'cần fill'."""
import copy, sys
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

HERE = r"D:\Document\AgenticCode\uav\MECSim\docs\slides"
SRC = HERE + r"\_template_copy.pptx"
OUT = HERE + r"\UAV_OFFLOADING_HUST.pptx"
ASSETS = HERE + r"\_assets"

NAVY = RGBColor(0x00, 0x32, 0x62)
RED = RGBColor(0xC1, 0x27, 0x2D)
INK = RGBColor(0x1F, 0x29, 0x37)
GREY = RGBColor(0x6B, 0x72, 0x80)
LIGHT = RGBColor(0xEE, 0xF2, 0xF7)
AMBER = RGBColor(0xFF, 0xF1, 0xC2)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Calibri"
FILL = "cần fill"

prs = Presentation(SRC)
layout = prs.slide_masters[0].slide_layouts[1]  # Section Header: blue band, title + content
tpl = list(prs.slides)
sldnum_xml = None
for sh in tpl[3].shapes:  # template slide 4 carries a slide-number placeholder
    if sh.is_placeholder and sh.placeholder_format.idx == 12:
        sldnum_xml = copy.deepcopy(sh._element)


def run_fmt(r, size, bold=False, color=INK, italic=False, font=FONT):
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    r.font.name = font


def add_runs(par, text, size, color=INK, bold=False, font=FONT):
    """text may contain **bold** and `code` segments."""
    import re
    for part in re.split(r"(\*\*.+?\*\*|`.+?`)", text):
        if not part:
            continue
        r = par.add_run()
        if part.startswith("**"):
            r.text = part[2:-2].replace("`", "")
            run_fmt(r, size, True, color, font=font)
        elif part.startswith("`"):
            r.text = part[1:-1]
            run_fmt(r, size, bold, NAVY, font="Consolas")
        else:
            r.text = part
            run_fmt(r, size, bold, color, font=font)


def textbox(slide, x, y, w, h, lines, size=18, color=INK, bullet=False, anchor=None,
            align=None, space=6, font=FONT, fill=None, line=None, margin=0.08):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    if anchor:
        tf.vertical_anchor = anchor
    if fill is not None:
        tb.fill.solid(); tb.fill.fore_color.rgb = fill
    if line is not None:
        tb.line.color.rgb = line; tb.line.width = Pt(1)
    if isinstance(lines, str):
        lines = [lines]
    for i, t in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space)
        if align:
            p.alignment = align
        if bullet:
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", "228600"); pPr.set("indent", "-228600")
            bu = pPr.makeelement(qn("a:buChar"), {"char": "•"})
            pPr.append(bu)
        add_runs(p, t, size, color, font=font)
    return tb


def new_slide(title, size=26):
    s = prs.slides.add_slide(layout)
    for ph in list(s.placeholders):
        if ph.placeholder_format.idx == 13:
            ph._element.getparent().remove(ph._element)
    t = s.shapes.title
    t.text_frame.text = ""
    p = t.text_frame.paragraphs[0]
    r = p.add_run(); r.text = title
    run_fmt(r, size, True, WHITE)
    t.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    if sldnum_xml is not None:
        s.shapes._spTree.append(copy.deepcopy(sldnum_xml))
    return s


def rule_card(slide, x, y, w, h, head, body_lines, size=15, fillc=LIGHT, headc=NAVY):
    box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    box.fill.solid(); box.fill.fore_color.rgb = fillc
    box.line.fill.background()
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.07), Inches(h))
    bar.fill.solid(); bar.fill.fore_color.rgb = headc; bar.line.fill.background()
    textbox(slide, x + 0.15, y + 0.05, w - 0.25, 0.4, f"**{head}**", size + 1, headc)
    textbox(slide, x + 0.15, y + 0.5, w - 0.25, h - 0.55, body_lines, size, bullet=True, space=4)


def table(slide, x, y, w, rows, colw, size=13, rowh=0.36, header=True, aligns=None, bold_last=False):
    nr, nc = len(rows), len(rows[0])
    gt = slide.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(rowh * nr))
    tbl = gt.table
    tblPr = tbl._tbl.tblPr
    # drop the built-in style banding so our explicit fills show
    tblPr.set("firstRow", "0"); tblPr.set("bandRow", "0")
    tot = sum(colw)
    for j, cw in enumerate(colw):
        tbl.columns[j].width = Inches(w * cw / tot)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Inches(rowh)
        for j, val in enumerate(row):
            c = tbl.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.06)
            c.margin_top = c.margin_bottom = Inches(0.02)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = c.text_frame; tf.word_wrap = True
            p = tf.paragraphs[0]
            fillcell = (val == FILL)
            if aligns and aligns[j] == "r":
                p.alignment = PP_ALIGN.RIGHT
            elif aligns and aligns[j] == "c":
                p.alignment = PP_ALIGN.CENTER
            c.fill.solid()
            if header and i == 0:
                c.fill.fore_color.rgb = NAVY
                add_runs(p, f"**{val}**", size, WHITE)
            elif fillcell:
                c.fill.fore_color.rgb = AMBER
                r = p.add_run(); r.text = FILL
                run_fmt(r, size, True, RED, italic=True)
            else:
                c.fill.fore_color.rgb = WHITE if i % 2 else LIGHT
                add_runs(p, val, size, INK, bold=(bold_last and i == nr - 1))
    return gt


def fix_picture_fit(slide, path, x, y, maxw, maxh):
    from PIL import Image
    im = Image.open(path); iw, ih = im.size
    sc = min(maxw / iw, maxh / ih)
    w, h = iw * sc, ih * sc
    slide.shapes.add_picture(path, Inches(x + (maxw - w) / 2), Inches(y + (maxh - h) / 2), Inches(w), Inches(h))


def note(slide, text):
    slide.notes_slide.notes_text_frame.text = text


# ---------------------------------------------------------------- 1 cover
cover = tpl[2]
for sh in cover.shapes:
    if sh.has_text_frame and sh.text_frame.text.startswith("PRESENTATION"):
        sh.text_frame.text = ""
        sh.top = Inches(2.2); sh.height = Inches(1.5); sh.width = Inches(8.6)
        sh.text_frame.word_wrap = True
        p = sh.text_frame.paragraphs[0]
        r = p.add_run(); r.text = "Energy-aware edge offloading cho UAV disaster analytics"
        run_fmt(r, 34, True, RED)
    elif sh.has_text_frame and sh.text_frame.text.startswith("SUBTITLE"):
        sh.text_frame.text = ""
        sh.top = Inches(4.0); sh.width = Inches(8.0)
        sh.text_frame.word_wrap = True
        for i, t in enumerate(["Giảm năng lượng biên mỗi tác vụ dưới cap DVR theo lớp, bằng policy tuyến tính 17 tham số học bằng CMA-ES",
                               "Báo cáo luận văn · 01/12/2026"]):
            p = sh.text_frame.paragraphs[0] if i == 0 else sh.text_frame.add_paragraph()
            p.space_after = Pt(8)
            r = p.add_run(); r.text = t
            run_fmt(r, 18 if i == 0 else 16, False, NAVY if i == 0 else GREY)

# ---------------------------------------------------------------- 2 context
s = new_slide("Bối cảnh: xử lý dữ liệu thiên tai tại thiết bị hay trên UAV?")
textbox(s, 0.5, 1.25, 7.4, 4.2, [
    "Thiết bị hiện trường thu ảnh để **phát hiện đối tượng, phân vùng ảnh và lập bản đồ**.",
    "Thiết bị bị giới hạn **pin và năng lực tính toán**; UAV mang máy chủ biên có thể nhận một phần tác vụ.",
    "**Xử lý tại thiết bị** tránh chi phí truyền dữ liệu.",
    "**Gửi lên UAV** có thể nhanh hơn, nhưng phải tính thời gian tải lên, chờ hàng đợi và trả kết quả.",
], size=20, bullet=True, space=12)
rule_card(s, 8.3, 1.3, 4.5, 3.0, "Khi ảnh mới đến",
          ["Quyết định ngay: `LOCAL` hay `UAV`?", "Phụ thuộc độ gấp, kích thước ảnh, hàng đợi và chất lượng đường truyền"], size=17)
textbox(s, 0.5, 5.6, 12.3, 0.9, "Trọng tâm: một quyết định offloading **theo từng tác vụ**, dựa trên thông tin có ngay khi tác vụ đến.",
        size=18, color=NAVY, fill=LIGHT, anchor=MSO_ANCHOR.MIDDLE)
note(s, "Khi một ảnh mới đến, hệ thống phải quyết định xử lý ở đâu. Quyết định phụ thuộc độ gấp của tác vụ, kích thước ảnh, hàng đợi và chất lượng đường truyền.")

# ---------------------------------------------------------------- 3 question
s = new_slide("Câu hỏi nghiên cứu")
textbox(s, 0.5, 1.25, 12.3, 1.5,
        "Với mỗi tác vụ mới, có thể chọn `LOCAL` hoặc `UAV` để **giảm năng lượng xử lý và truyền nhận**, trong khi **mỗi lớp tác vụ vẫn đạt cap DVR riêng** theo mức khẩn (DETECT < 1%, SEGMENT < 5%, MAP < 10%) hay không?",
        size=22, color=NAVY, fill=LIGHT, anchor=MSO_ANCHOR.MIDDLE, margin=0.2)
textbox(s, 0.5, 3.0, 12.3, 3.6, [
    "Ba lớp có mức khẩn khác nhau, nên một ngưỡng DVR trung bình chung **không bảo vệ lớp nào có chủ đích**.",
    "Quyết định tốt phải tính cả tác vụ hiện tại và **tải đã tích lũy ở hai nơi xử lý**.",
    "Thí nghiệm chính cố định quỹ đạo UAV, tần số CPU và lịch EDF để đo riêng tác động của quyết định offloading.",
    "Cap 1/5/10% là **ngưỡng giả định trong mô phỏng**, không phải SLA thật; độ khả thi của SEGMENT < 5% chưa biết và là một kết quả cần báo cáo.",
], size=18, bullet=True, space=10)

# ---------------------------------------------------------------- 4 related work
s = new_slide("Đề tài kế thừa gì từ các nghiên cứu trước?")
table(s, 0.5, 1.3, 12.3, [
    ["Nghiên cứu", "Liên hệ với đề tài"],
    ["**Azfar, Huang và Ke (2025)**", "UAV hỗ trợ điện toán biên khi thiết bị hiện trường gián đoạn điện hoặc kết nối; nguồn tham chiếu cho bối cảnh ứng phó thiên tai."],
    ["**Ale và cộng sự (2021)**", "Học tăng cường sâu cho offloading có xét năng lượng và deadline. Đề tài dùng **E2E-DQN thích nghi**, giới hạn hành động về `LOCAL`/`UAV` để so sánh trong MECSim."],
    ["**Hansen: CMA-ES**", "Phương pháp tìm bộ trọng số liên tục khi chất lượng nghiệm đo qua mô phỏng."],
], [3, 9], size=16, rowh=0.95)
textbox(s, 0.5, 5.2, 12.3, 1.0,
        "Đề tài kiểm tra một **policy offloading tuyến tính gọn** với mục tiêu năng lượng và ngưỡng deadline phát biểu riêng, huấn luyện với **cap DVR theo lớp** để xem việc đưa độ ưu tiên và năng lượng vào mục tiêu tác động thế nào.",
        size=17, color=NAVY, fill=LIGHT, anchor=MSO_ANCHOR.MIDDLE, margin=0.2)
textbox(s, 0.5, 6.3, 12.3, 0.35, "arXiv: Azfar 2501.15305 · Ale 2103.07811 · Hansen 1604.00772", size=11, color=GREY)

# ---------------------------------------------------------------- 5 model & decision (diagram)
s = new_slide("Mô hình và quyết định")


def box(slide, x, y, w, h, text, fillc, fc=WHITE, size=16, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    b = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    b.fill.solid(); b.fill.fore_color.rgb = fillc; b.line.fill.background()
    tf = b.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.06)
    for i, t in enumerate(text if isinstance(text, list) else [text]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        add_runs(p, t, size, fc)
    return b


def arrow(slide, x1, y1, x2, y2, color=GREY):
    c = slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color; c.line.width = Pt(2.5)
    ln = c.line._get_or_add_ln()
    tail = ln.makeelement(qn("a:tailEnd"), {"type": "triangle"})
    ln.append(tail)


box(s, 0.5, 2.6, 2.3, 1.4, ["**Thiết bị**", "tác vụ mới đến"], NAVY, size=17)
box(s, 3.2, 2.2, 2.8, 2.2, ["**Quyết định**"], RGBColor(0xB4, 0x53, 0x09), size=16, shape=MSO_SHAPE.DIAMOND)
arrow(s, 2.8, 3.3, 3.2, 3.3)
box(s, 6.6, 1.5, 2.6, 1.1, ["**`LOCAL`**", "hàng đợi + xử lý tại thiết bị"], GREY, size=15)
box(s, 6.6, 3.9, 2.6, 1.1, ["**`UAV`**", "tải lên → hàng đợi → xử lý"], RED, size=15)
arrow(s, 5.5, 2.8, 6.6, 2.05)
arrow(s, 5.5, 3.8, 6.6, 4.4)
box(s, 10.0, 3.9, 2.8, 1.1, ["**Trả kết quả**", "về thiết bị"], NAVY, size=15)
arrow(s, 9.2, 4.45, 10.0, 4.45)
textbox(s, 0.5, 5.4, 12.3, 1.5, [
    "**Đầu vào:** khối lượng tính toán ước lượng, kích thước ảnh, thời hạn, trạng thái CPU, hàng đợi và đường truyền.",
    "**Nhánh `UAV`** gồm cả chiều tải lên và chiều trả kết quả về thiết bị.",
], size=17, bullet=True, space=6)

# ---------------------------------------------------------------- 6 objective
s = new_slide("Hàm mục tiêu: giảm năng lượng biên, ràng buộc DVR từng lớp")
textbox(s, 0.5, 1.2, 12.3, 0.8,
        "min J(θ)   với   DVR_c(θ) ≤ κ_c,   c ∈ {DETECT, SEGMENT, MAP},   (κ) = (1%, 5%, 10%)",
        size=22, color=NAVY, fill=LIGHT, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER, font="Cambria Math")
textbox(s, 0.5, 2.1, 6.3, 2.6, [
    "**θ ∈ R¹⁷**: tham số policy tuyến tính.",
    "**J(θ) = ΣE_biên / ΣN_phát sinh**: năng lượng biên (CPU + TX + RX tăng thêm) trên **mỗi tác vụ phát sinh**.",
    "**DVR_c = 1 − ΣK_c / ΣN_c**: tỷ lệ tác vụ lớp c không đúng hạn.",
    "Mẫu số là **mọi** tác vụ phát sinh nên không thể giảm J hay DVR bằng cách bỏ tác vụ khó.",
], size=15, bullet=True, space=5)
rule_card(s, 7.1, 2.1, 5.7, 2.6, "Khóa so sánh (vượt cap ξ = Σ max(0, DVR_c − κ_c))",
          ["(a) ξ > 0 hay không: đạt cả ba cap đứng trước", "(b) ξ nhỏ hơn đứng trước", "(c) J thấp hơn", "(d) DVR thấp hơn",
           "Vượt cap nhỏ không bị loại, chỉ xếp sau và được báo cáo"], size=14)
table(s, 0.5, 4.85, 12.3, [
    ["Lớp", "Mức khẩn", "Cap", "Ví dụ ứng phó thiên tai"],
    ["`DETECT`", "Khẩn cấp (1–3 s)", "< 1%", "Phát hiện người sống sót để đội cứu hộ chuyển hướng ngay"],
    ["`SEGMENT`", "Trung bình (8–20 s)", "< 5%", "Phân vùng vùng ngập, đường sạt lở để chọn lối vào"],
    ["`MAP`", "Thấp nhất (30–90 s)", "< 10%", "Ghép bản đồ thiệt hại tổng thể phục vụ điều phối"],
], [1.3, 2.3, 1, 7.7], size=13, rowh=0.38)
textbox(s, 0.5, 6.45, 12.3, 0.55, "Cap là **giả định** của đề tài. Nếu cả ba cap đều chạm, DVR gộp là 4,15%. Độ khả thi SEGMENT < 5% chưa biết.", size=13, color=GREY)

# ---------------------------------------------------------------- 7 encoding
s = new_slide("Mã hóa lời giải: policy tuyến tính 17 tham số")
textbox(s, 0.5, 1.2, 4.6, 5.6, [
    "**s_i = wᵀx_i + b**",
    "16 trọng số + 1 hệ số chặn = một nghiệm ứng viên.",
    "Nếu s_i > 0 và UAV còn hoạt động chọn `UAV`, còn lại chọn `LOCAL`.",
    "`MAP` là lớp tham chiếu; độ ưu tiên suy ra từ loại tác vụ.",
    "Đặc trưng chuẩn hóa về [0, 1]. **Khởi tạo = `SHORTEST_FINISH`** (UAV nếu xong sớm hơn): `local_finish` = +1, `uav_finish` = −1, còn lại 0.",
    "Vì sao: cùng thang đo; đủ nhỏ để CMA-ES hội tụ trong 57.600 episode; không bắt đầu từ policy ngẫu nhiên.",
], size=15, bullet=False, space=8)
P = [("1", "est_cycles", "tác vụ", "Số chu kỳ CPU ước lượng"), ("2", "input_bytes", "tác vụ", "Kích thước đầu vào"),
     ("3", "slack", "tác vụ", "Thời gian còn đến deadline"), ("4", "class0", "tác vụ", "Cờ lớp DETECT"),
     ("5", "class1", "tác vụ", "Cờ lớp SEGMENT"), ("6", "local_backlog_s", "cục bộ", "Tồn đọng hàng đợi"),
     ("7", "local_speed", "cục bộ", "Tốc độ xử lý"), ("8", "local_tasks", "cục bộ", "Số tác vụ chờ"),
     ("9", "uav_backlog_s", "UAV", "Tồn đọng hàng đợi"), ("10", "uav_tasks", "UAV", "Số tác vụ chờ"),
     ("11", "uplinks", "kênh", "Số liên kết đang dùng"), ("12", "distance", "kênh", "Khoảng cách tới UAV"),
     ("13", "local_finish", "dự báo", "Xong nếu xử lý cục bộ (+1)"), ("14", "uav_finish", "dự báo", "Xong nếu gửi UAV (−1)"),
     ("15", "local_energy", "dự báo", "Năng lượng nếu cục bộ"), ("16", "uav_energy", "dự báo", "Năng lượng nếu gửi UAV"),
     ("17", "b", "chặn", "Thiên lệch chung")]
rows = [["#", "Tham số", "Nhóm", "Ý nghĩa"]] + [[a, f"`{b}`", c, d] for a, b, c, d in P[:9]]
table(s, 5.3, 1.2, 7.5, rows, [0.5, 2.4, 1.0, 3.6], size=11, rowh=0.29)
rows = [["#", "Tham số", "Nhóm", "Ý nghĩa"]] + [[a, f"`{b}`", c, d] for a, b, c, d in P[9:]]
table(s, 5.3, 4.25, 7.5, rows, [0.5, 2.4, 1.0, 3.6], size=11, rowh=0.29)
note(s, "Một nghiệm là một quy tắc dùng lại cho mọi tác vụ. Khi ảnh mới đến, trạng thái x_i thay đổi, còn bộ trọng số đã huấn luyện được giữ cố định.")

# ---------------------------------------------------------------- 8 CMA-ES steps
s = new_slide("CMA-ES tìm trọng số bằng mô phỏng")
textbox(s, 0.5, 1.15, 12.3, 0.7,
        "Giữ phân phối Gauss N(m, σ²C) trên 17 chiều (m tâm, σ độ rộng bước, C hướng). Mỗi thế hệ gồm năm bước:",
        size=15, color=GREY)
steps = [("1  Lấy mẫu", "λ = 24 cá thể θ_k ~ N(m, σ²C). Thế hệ đầu: m = SHORTEST_FINISH, σ0 = 0,2, C = I."),
         ("2  Chấm điểm", "Chạy cả 24 cá thể trên cùng 16 kịch bản mới của thế hệ; thu DVR từng lớp và J."),
         ("3  Xếp hạng", "Khóa (ξ>0, ξ, J, DVR) so sánh từ điển → hạng 0…23. **CMA-ES chỉ nhìn hạng**, không cần hàm gộp DVR và joule."),
         ("4  Chọn & cập nhật", "12 cá thể tốt nhất (μ = λ/2) cập nhật tâm theo trọng số log; σ và C cập nhật theo bước đi của tâm (pycma 4.6.0)."),
         ("5  Checkpoint", "Checkpoint là **tâm m**. Mỗi 10 thế hệ chấm trên 20 kịch bản selection. Ngân sách 57.600 episode (24 × 16 × 150).")]
y = 1.85
for h, b in steps:
    box(s, 0.5, y, 2.3, 0.85, f"**{h}**", NAVY, size=15, shape=MSO_SHAPE.RECTANGLE)
    textbox(s, 2.9, y, 5.6, 0.85, b, size=13, anchor=MSO_ANCHOR.MIDDLE, space=0, fill=LIGHT)
    y += 0.97
textbox(s, 8.8, 1.85, 4.0, 0.4, "**m′ = Σ w_i θ_(i),  w_i ∝ ln(12,5) − ln i**", size=14, color=NAVY, font="Cambria Math")
table(s, 8.8, 2.35, 4.0, [["Hạng", "w"], ["1", "0,245"], ["2", "0,178"], ["3", "0,138"], ["4", "0,110"], ["…", "…"], ["11", "0,012"], ["12", "0,004"]],
      [1, 1], size=12, rowh=0.32, aligns=["c", "c"])
textbox(s, 8.8, 5.0, 4.0, 1.8, ["Top-3 chiếm **56%** tâm mới.", "μ_eff ≈ **7,0** (nếu bằng nhau sẽ là 12)."], size=14, bullet=True)
note(s, "w_i log giảm dần: cá thể hạng 1 đóng góp ~25%, hạng 12 chưa đến 0,5%. mu_eff = 1/sum(w_i^2) ~ 7,0.")

# ---------------------------------------------------------------- 9 pseudocode
s = new_slide("Mã giả CMA-ES huấn luyện policy")
code = """Đầu vào: θ0, σ0, λ, μ, E, G, κ_c, V, S_sel
Policy: π_θ(x) = UAV nếu θ[1..16]·x + θ[17] > 0, ngược lại LOCAL
 1: m ← θ0;  σ ← σ0;  C ← I;  p_σ ← 0;  p_c ← 0
 2: best ← (θ0, key(θ0 trên S_sel))
 3: for g = 1 … G do
 4:   B_g ← E kịch bản mới của thế hệ g
 5:   for k = 1 … λ do
 6:     y_k ~ N(0, C);  θ_k ← m + σ·y_k
 7:     chạy π_θk trên mọi kịch bản trong B_g
 8:     J_k    ← Σ E_biên / Σ N_phát sinh
 9:     DVR_kc ← 1 − Σ K_c / Σ N_c
10:     ξ_k    ← Σ_c max(0, DVR_kc − κ_c)
11:     key_k  ← ([ξ_k>0], ξ_k, J_k, DVR_k)
12:   end for
13:   sắp xếp theo key tăng dần   # chỉ dùng thứ hạng
14:   y_w ← Σ_{i=1..μ} w_i · y_(i)
15:   m   ← m + σ·y_w
16:   p_σ ← (1−c_σ)p_σ + √(c_σ(2−c_σ)μ_eff)·C^(−1/2) y_w
17:   σ   ← σ·exp((c_σ/d_σ)(‖p_σ‖/E‖N(0,I)‖ − 1))
18:   p_c ← (1−c_c)p_c + h_σ√(c_c(2−c_c)μ_eff)·y_w
19:   C   ← (1−c_1−c_μ)C + c_1 p_c p_cᵀ + c_μ Σ w_i y_(i) y_(i)ᵀ
20:   if g mod V = 0 or g = G then
21:     s ← key(m trên S_sel)
22:     if s < best.key then best ← (m, s)
23:   end if
24: end for
25: return best.θ        # đóng băng, chạy VAL một lần"""
tb = textbox(s, 0.4, 1.2, 8.2, 5.2, code.split("\n"), size=11.5, font="Consolas", space=0, fill=RGBColor(0xF6, 0xF8, 0xFA), line=RGBColor(0xD0, 0xD7, 0xDE))
rule_card(s, 8.85, 1.2, 4.0, 2.75, "Đọc mã giả",
          ["Dòng 11 và 13: khóa so sánh → thứ hạng, CMA-ES chỉ thấy hạng", "Dòng 14–15: tâm mới từ μ = 12 cá thể tốt nhất",
           "Dòng 16–19: cập nhật σ, C (quy tắc chuẩn Hansen 2016, do pycma chạy)"], size=12)
rule_card(s, 8.85, 4.1, 4.0, 2.85, "Vì sao CMA-ES",
          ["Mục tiêu chỉ cho thứ tự giữa các cá thể", "Mỗi lần chấm là một mô phỏng có nhiễu", "Cần optimizer chỉ dùng hạng và tự học hướng, độ rộng tìm kiếm"],
          size=12, headc=RED)

# ---------------------------------------------------------------- 10 scenario figure
s = new_slide("Kịch bản mô phỏng phân tích dữ liệu thiên tai")
fix_picture_fit(s, ASSETS + r"\scenario-diagram.png", 1.5, 1.15, 10.3, 5.5)

# ---------------------------------------------------------------- 11 task classes
s = new_slide("Ba lớp tác vụ và bố trí mô phỏng")
textbox(s, 0.5, 1.2, 12.3, 1.2, [
    "**10 thiết bị mặt đất** đặt ngẫu nhiên trong vùng **600 m × 600 m** (PI3B, PI4B, Jetson Nano, xác suất bằng nhau).",
    "**1 UAV** bay vòng cố định (r = 200 m, 10 m/s, cao 100 m); hàng đợi EDF có chiếm quyền.",
], size=17, bullet=True, space=6)
table(s, 0.5, 2.75, 12.3, [
    ["Tác vụ", "Đặc điểm mô phỏng", "Deadline", "Tỷ lệ", "Ưu tiên"],
    ["**`DETECT`**", "Nhẹ (0,3 MB, 0,3 Gcycle), cần phản hồi nhanh", "1–3 s", "40%", "3 (khẩn cấp)"],
    ["**`SEGMENT`**", "Đầu vào lớn, kích thước ảnh lấy mẫu từ RescueNet (2,1 Gcycle)", "8–20 s", "45%", "2 (trung bình)"],
    ["**`MAP`**", "Tính toán lớn nhất (4 MB, 10 Gcycle)", "30–90 s", "15%", "1 (thấp nhất)"],
], [1.6, 5.6, 1.3, 1, 1.9], size=15, rowh=0.55)
textbox(s, 0.5, 5.15, 12.3, 1.8, [
    "Chỉ `SEGMENT` có số đo (ảnh RescueNet; 2,1 Gcycle đo trên DeepLabV3-MobileNetV3). `DETECT`, `MAP`, tỷ lệ 40/45/15%, deadline và **độ ưu tiên là giả định**.",
    "Pin không bao giờ cạn trong các kịch bản này nên **không ảnh hưởng kết quả**. Chỉ số phản ánh việc phục vụ tác vụ **trong mô phỏng**.",
], size=15, bullet=True, space=6, color=INK)

# ---------------------------------------------------------------- 12 parameter sources
s = new_slide("Nguồn của các tham số")
rule_card(s, 0.5, 1.3, 6.0, 3.0, "Có nguồn",
          ["Công suất bay UAV (Zeng và cộng sự, 2019)", "Pin và công suất thiết bị (Azfar và cộng sự, 2025)",
           "Khối lượng SEGMENT: đo 0,524 s/ảnh (TASK_CALIBRATION)"], size=16)
rule_card(s, 6.8, 1.3, 6.0, 3.0, "Giả định của đề tài",
          ["Kênh, băng thông, tải hệ thống, hình học", "Khối lượng DETECT / MAP", "Mọi deadline, tỷ lệ lớp 40/45/15%", "Độ ưu tiên và cap DVR"],
          size=16, headc=RED)
textbox(s, 0.5, 4.7, 12.3, 1.6,
        "Cấu hình v21-main-model.json; EDF có ngắt, không admission control. Vì vậy kết luận là về **mô phỏng**, không phải dự đoán cho hệ thống thật.",
        size=18, color=NAVY, fill=LIGHT, anchor=MSO_ANCHOR.MIDDLE, margin=0.25)

# ---------------------------------------------------------------- 13 data split
s = new_slide("Chia tập dữ liệu và đối chứng")
fix_picture_fit(s, ASSETS + r"\data-split.png", 0.4, 1.2, 7.4, 4.2)
textbox(s, 8.0, 1.2, 4.9, 4.4, [
    "**Train**: kịch bản sinh từ seed huấn luyện (bố trí 1000–1999).",
    "**Selection**: 5 bố trí × 30 = 150 kịch bản, chọn checkpoint và tham số heuristic. **Không báo cáo.**",
    "**Development validation**: 5 × 30 = 150 kịch bản, **chỉ báo cáo**, giống nhau cho mọi phương pháp.",
    "Chọn và báo cáo trên cùng một tập sẽ lạc quan do chọn lọc.",
], size=14, bullet=True, space=8)
textbox(s, 0.4, 5.55, 12.5, 1.45, [
    "**Đối chứng:** `ALL_LOCAL`, `ALL_UAV`, `RANDOM`, `THRESHOLD_5`, heuristic `SHORTEST_FINISH`, `DEADLINE_ENERGY` và Ale E2E-DQN có ưu tiên (5 seed).",
    "**CMA-ES** chạy 10 seed (0–9); heuristic đã chỉnh tham số trên selection (32 chính sách), không cấu hình nào vừa đạt DVR ≤ 5% vừa rẻ hơn `SHORTEST_FINISH + EDF`.",
], size=13, bullet=True, space=4)

# ---------------------------------------------------------------- 14 metrics
s = new_slide("Các chỉ số đánh giá")
table(s, 0.5, 1.25, 12.3, [
    ["Chỉ số", "Công thức", "Quy ước"],
    ["**DVR**", "1 − K/N", "Mẫu số là mọi tác vụ phát sinh; vi phạm chỉ là trễ deadline."],
    ["**DVR theo lớp**", "DVR_c = 1 − K_c/N_c", "Gộp theo tổng số tác vụ của lớp qua các episode."],
    ["**Mức vượt cap**", "ξ = Σ_c max(0, DVR_c − κ_c)", "Tổng điểm phần trăm vượt cap của ba lớp; ξ = 0 là đạt cả ba cap."],
    ["**J biên / tác vụ phát sinh**", "J = E_biên / N", "Điện CPU + TX + RX tăng thêm do offloading, kể cả tác vụ sau đó trễ hạn; gộp tổng trên tổng."],
], [2.6, 3.0, 6.7], size=14, rowh=0.7)
textbox(s, 0.5, 4.95, 12.3, 1.9, [
    "**Vì sao ràng buộc DVR mà chỉ so J:** gộp hai đại lượng thành một điểm buộc phải chọn hệ số tùy ý. DVR theo lớp là **ràng buộc**, năng lượng được so trong nhóm thỏa ràng buộc.",
    "CMA-ES 10 seed: trung bình ± độ lệch chuẩn giữa seed; so với baseline dùng hiệu ghép cặp, CI 95% bootstrap theo cặp và theo bố trí.",
    "Chỉ số phụ (độ trễ trung bình và P95, J toàn hệ thống trên tác vụ đúng hạn, pin UAV) có trong bảng đầy đủ.",
], size=14, bullet=True, space=6)

# ---------------------------------------------------------------- 15 comparison
s = new_slide("So sánh các phương pháp trên development validation")
table(s, 0.5, 1.2, 12.3, [
    ["Phương pháp", "DVR ↓", "Năng lượng biên / tác vụ phát sinh ↓"],
    ["`ALL_LOCAL + EDF` (sàn năng lượng)", "29,49%", "9,55 J"],
    ["`ALL_UAV + EDF` (trần năng lượng)", "51,79%", "25,71 J"],
    ["`RANDOM + EDF` (50/50)", "10,21%", "18,97 J"],
    ["`THRESHOLD_5 + EDF`", "5,84%", "19,46 J"],
    ["`SHORTEST_FINISH + EDF` (heuristic đã chọn)", "4,73%", "18,15 J"],
    ["`DEADLINE_ENERGY + EDF`", "6,72%", "19,33 J"],
    ["Ale E2E-DQN có ưu tiên (5 seed)", FILL, FILL],
    ["CMA-ES, cap 5% gộp (10 seed, mốc so sánh)", "4,98% ± 0,17", "15,89 ± 0,05 J (−2,20 J)"],
    ["**CMA-ES, cap theo lớp 1/5/10% (10 seed, kết quả chính)**", FILL, FILL],
], [6.3, 2.4, 3.6], size=14, rowh=0.42, aligns=["l", "r", "r"])
textbox(s, 0.5, 5.55, 12.3, 1.45, [
    "`ALL_LOCAL` rẻ chỉ vì bỏ lỡ 29% deadline; `ALL_UAV` vi phạm hơn một nửa vì hàng đợi UAV: hai hàng này là sàn/trần tham khảo, không phải đối thủ.",
    "Mốc cap 5% gộp: CMA-ES tiết kiệm hơn `SHORTEST_FINISH` ở cả 5 bố trí; CI 95% của chênh lệch J [−2,33; −2,07] theo cặp, [−2,74; −1,42] theo cụm bố trí. 5/10 seed vượt trần 5% trên VAL (cao nhất 5,21%).",
], size=13, bullet=True, space=4)

# ---------------------------------------------------------------- 16 per-class DVR
s = new_slide("Vi phạm deadline đến từ lớp tác vụ nào?")
table(s, 0.5, 1.2, 12.3, [
    ["Thuật toán", "DETECT", "SEGMENT", "MAP", "Nguồn vi phạm D/S/M", "DVR tổng", "J/tác vụ"],
    ["`ALL_LOCAL + EDF`", "9,16%", "33,10%", "69,63%", "13 / 51 / 36%", "28,99%", "9,55"],
    ["`ALL_UAV + EDF`", "22,68%", "91,82%", "12,54%", "17 / 79 / 4%", "52,32%", "25,71"],
    ["`RANDOM + EDF`", "2,91%", "14,52%", "15,81%", "12 / 65 / 24%", "10,07%", "18,97"],
    ["`THRESHOLD_5 + EDF`", "2,03%", "10,32%", "2,16%", "14 / 80 / 6%", "5,79%", "19,46"],
    ["`SHORTEST_FINISH + EDF`", "4,65%", "5,89%", "0,25%", "41 / 58 / 1%", "4,55%", "18,15"],
    ["`DEADLINE_ENERGY + EDF`", "1,56%", "13,57%", "0,29%", "9 / 90 / 1%", "6,78%", "19,33"],
    ["CMA-ES cap 5% gộp (mốc)", "0,05%", "6,15%", "15,18%", "0 / 55 / 45%", "5,06%", "15,89"],
], [3.0, 1.2, 1.3, 1.2, 2.1, 1.3, 1.2], size=13, rowh=0.4, aligns=["l", "r", "r", "r", "c", "r", "r"])
textbox(s, 0.5, 4.6, 12.3, 2.4, [
    "**Heuristic vi phạm ở lớp ngắn hạn:** `SHORTEST_FINISH` vi phạm chủ yếu ở DETECT và SEGMENT; `DEADLINE_ENERGY` gửi nhiều lên UAV nhưng SEGMENT vi phạm 13,6% (nguyên nhân là giả thuyết, chưa kiểm chứng).",
    "**CMA-ES với cap 5% gộp đổi cơ cấu vi phạm:** gần như không vi phạm DETECT (0,05%) nhưng vi phạm MAP 15,2%, tức dồn \"ngân sách vi phạm\" vào lớp deadline dài; tiết kiệm đi kèm hy sinh MAP.",
    "**Hàm ý:** cap gộp coi mọi tác vụ như nhau nên không bảo vệ lớp nào có chủ đích → đặt cap theo lớp 1/5/10%. Chưa policy nào đạt cả ba cap; SEGMENT vượt ở mọi hàng.",
], size=13, bullet=True, space=5)

# ---------------------------------------------------------------- 17 main result (class cap)
s = new_slide("Kết quả chính: CMA-ES với cap DVR theo lớp")
table(s, 0.5, 1.2, 12.3, [
    ["Thuật toán", "DETECT (<1%)", "SEGMENT (<5%)", "MAP (<10%)", "Mức vượt ξ", "J biên / tác vụ"],
    ["Cap 5% gộp + CMA-ES (mốc)", "0,05%", "6,15%", "15,18%", "6,33 pp", "15,89"],
    ["`SHORTEST_FINISH + EDF` (mốc)", "4,65%", "5,89%", "0,25%", "4,54 pp", "18,15"],
    ["**Cap theo lớp + CMA-ES (10 seed)**", FILL, FILL, FILL, FILL, FILL],
    ["Ale-DQN có ưu tiên (5 seed)", FILL, FILL, FILL, FILL, FILL],
], [3.9, 1.7, 1.7, 1.6, 1.6, 1.8], size=14, rowh=0.52, aligns=["l", "r", "r", "r", "r", "r"])
rule_card(s, 0.5, 4.0, 6.0, 2.6, "Cách đọc khi có số",
          ["Ngưỡng đăng ký trước: ξ trung bình ≤ 1 pp trên VAL, J không cao hơn mốc cap 5% quá 0,5 J",
           "Báo cáo trung bình ± độ lệch chuẩn giữa seed và hiệu ghép cặp với `SHORTEST_FINISH`",
           "Nếu SEGMENT < 5% không khả thi, đó là kết quả cần báo cáo"], size=13)
rule_card(s, 6.8, 4.0, 6.0, 2.6, "Sweep siêu tham số CMA-ES",
          ["Đổi một yếu tố quanh σ0 = 0,2, λ = 24, 16 episode", "σ0 ∈ {0,05; 0,1; 0,4; 0,8} · λ ∈ {8, 12, 48, 60} · episode ∈ {2, 4, 8, 32}",
           "12 cấu hình × 3 seed (5–7), chỉ sàng lọc (n = 3)", "Kết quả sweep: cần fill"], size=13, headc=RED)

# ---------------------------------------------------------------- 18 trade-off
s = new_slide("Đánh đổi về độ trễ và giới hạn của mã hóa lời giải")
table(s, 0.5, 1.2, 12.3, [
    ["Trên VAL (mốc cap 5% gộp)", "`SHORTEST_FINISH`", "CMA-ES"],
    ["Độ trễ trung bình / P95", "5,88 / 23,1 s", "6,38 / 30,9 s"],
    ["Năng lượng biên / tác vụ đúng hạn", "19,01 J", "16,74 J"],
    ["Năng lượng toàn hệ thống / tác vụ đúng hạn", "≈ 530 J", "≈ 530 J"],
    ["Tỷ lệ gửi lên UAV", "≈ 23%", "≈ 47–50%"],
    ["Cap theo lớp + CMA-ES", FILL, FILL],
], [5.5, 3.4, 3.4], size=14, rowh=0.45, aligns=["l", "r", "r"])
textbox(s, 0.5, 4.1, 12.3, 2.9, [
    "Policy học được đổi thêm khoảng 7–8 s ở P95 để lấy năng lượng; năng lượng **toàn hệ thống** gần như không đổi vì điện đẩy UAV chiếm gần hết: mức tiết kiệm 2 J chỉ là phần biên.",
    "Không episode nào UAV hết pin trong horizon.",
    "**Giới hạn của mã hóa:** policy tuyến tính không biểu diễn được luật điều kiện kiểu `DEADLINE_ENERGY` và không có đặc trưng hiệu (thời gian còn lại trừ thời gian xong); có thể thêm đặc trưng dẫn xuất ở biến thể sau.",
    "Các tham số tốc độ học của CMA-ES (c_σ, c_c, c₁, c_μ) không sweep vì pycma đặt theo số chiều và μ_eff.",
], size=14, bullet=True, space=6)

# ---------------------------------------------------------------- 19 meaning / limits
s = new_slide("Ý nghĩa, giới hạn và bước xác nhận")
textbox(s, 0.5, 1.2, 12.3, 4.5, [
    "**Ý nghĩa.** Liệu giảm được năng lượng biên khi từng lớp tác vụ phải đạt cap DVR theo mức khẩn; kết quả cap theo lớp: **cần fill**, hiện chưa có kết luận.",
    "**Phạm vi.** Mô phỏng một UAV làm nút biên, quỹ đạo cố định; báo cáo trên development validation (5 bố trí nên CI có thể hẹp hơn thực tế).",
    "**Chưa thử:** đường bay thích ứng, từ chối tác vụ, tuổi thọ và hết pin, mất kết nối ngoài tầm phủ, tải nền, nhiều UAV, tần số CPU thay đổi.",
    "**Độ ưu tiên và cap** là giả định; chưa có ý kiến chuyên gia ứng phó thiên tai xác nhận 1/5/10%. Kết luận chỉ về CMA-ES (10 seed).",
    "**Mức độ khó.** Heuristic mạnh nhất đã gần ngưỡng (4,73%), nên cải thiện nằm ở năng lượng biên (−2,2 J trên 18,15 J) trong vùng đã thỏa ràng buộc.",
], size=16, bullet=True, space=9)
textbox(s, 0.5, 5.85, 12.3, 1.1,
        "Câu hỏi: giảm năng lượng biên khi mỗi lớp đạt cap DVR riêng 1/5/10%. Baseline mạnh nhất là `SHORTEST_FINISH`; kết quả CMA-ES cap theo lớp so với baseline và E2E-DQN có ưu tiên: cần fill.",
        size=15, color=NAVY, fill=LIGHT, anchor=MSO_ANCHOR.MIDDLE, margin=0.2)

# ---------------------------------------------------------------- 20 thank you
ty = tpl[12]

# ---- reorder: cover, content..., thank you; drop template slides we do not use
sldIdLst = prs.slides._sldIdLst
ids = list(sldIdLst)
keep_front = ids[2]          # template slide 3 = cover
keep_back = ids[12]          # template slide 13 = thank you
new_ids = ids[13:]
for el in ids:
    sldIdLst.remove(el)
for el in [keep_front] + new_ids + [keep_back]:
    sldIdLst.append(el)
# drop the unused template slides' relationships (clean.py will purge parts)
for el in ids:
    if el not in (keep_front, keep_back) and el not in new_ids:
        prs.part.drop_rel(el.rId)
prs.save(OUT)
print("saved", OUT, len(prs.slides._sldIdLst), "slides")
