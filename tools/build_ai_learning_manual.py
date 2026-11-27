import os
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUT = Path(
    os.environ.get(
        "CSAA_MANUAL_OUTPUT",
        ROOT / "docs" / "CSAA_AI_Student_Project_Learning_Manual.docx",
    )
)

BLUE = "2E74B5"
NAVY = "1F4D78"
TEAL = "168B8C"
GOLD = "C58B2A"
INK = "172033"
MUTED = "5E6C84"
PALE_BLUE = "E8EEF5"
PALE_TEAL = "EAF6F5"
PALE_GOLD = "FFF4DB"
PALE_RED = "FDECEC"
WHITE = "FFFFFF"
USABLE_DXA = 9360


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_geometry(table, widths, indent=120):
    table.autofit = False
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(sum(widths)))
    tbl_w.set(qn("w:type"), "dxa")
    tbl_ind = tbl_pr.find(qn("w:tblInd"))
    if tbl_ind is None:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), str(indent))
    tbl_ind.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width in widths:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)
    for row in table.rows:
        for idx, cell in enumerate(row.cells):
            width = widths[min(idx, len(widths) - 1)]
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(width))
            tc_w.set(qn("w:type"), "dxa")
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)


def set_run(run, size=11, bold=False, color=INK, italic=False, mono=False):
    font = "Consolas" if mono else "Calibri"
    run.font.name = font
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), font)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), font)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor.from_string(color)


def configure_styles(doc):
    sec = doc.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11)
    sec.top_margin = Inches(1)
    sec.bottom_margin = Inches(1)
    sec.left_margin = Inches(1)
    sec.right_margin = Inches(1)
    sec.header_distance = Inches(0.492)
    sec.footer_distance = Inches(0.492)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    normal.font.size = Pt(11)
    normal.font.color.rgb = RGBColor.from_string(INK)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    specs = {
        "Heading 1": (16, BLUE, 18, 10),
        "Heading 2": (13, BLUE, 14, 7),
        "Heading 3": (12, NAVY, 10, 5),
    }
    for style_name, (size, color, before, after) in specs.items():
        style = doc.styles[style_name]
        style.font.name = "Calibri"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    for style_name in ("List Bullet", "List Number"):
        style = doc.styles[style_name]
        style.font.name = "Calibri"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.font.size = Pt(11)
        style.paragraph_format.left_indent = Inches(0.375)
        style.paragraph_format.first_line_indent = Inches(-0.188)
        style.paragraph_format.space_after = Pt(4)
        style.paragraph_format.line_spacing = 1.25

    code = doc.styles.add_style("Code Block", 1)
    code.font.name = "Consolas"
    code._element.rPr.rFonts.set(qn("w:ascii"), "Consolas")
    code._element.rPr.rFonts.set(qn("w:hAnsi"), "Consolas")
    code._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    code.font.size = Pt(9)
    code.font.color.rgb = RGBColor.from_string(INK)
    code.paragraph_format.space_before = Pt(0)
    code.paragraph_format.space_after = Pt(0)
    code.paragraph_format.line_spacing = 1.0


def add_field(paragraph, instruction):
    run = paragraph.add_run()
    fld_char = OxmlElement("w:fldChar")
    fld_char.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([fld_char, instr, separate, text, end])


def add_header_footer(doc):
    section = doc.sections[0]
    hp = section.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run(hp.add_run("CSAA | AI Student Support Assistant"), size=8.5, color=MUTED)
    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(fp.add_run("Learning Manual  |  "), size=8.5, color=MUTED)
    add_field(fp, "PAGE")


def add_para(doc, text="", bold=False, color=INK, italic=False, align=None, after=6):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    set_run(p.add_run(text), bold=bold, color=color, italic=italic)
    return p


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        if isinstance(item, tuple):
            lead, rest = item
            set_run(p.add_run(lead), bold=True)
            set_run(p.add_run(rest))
        else:
            set_run(p.add_run(item))


def add_numbered(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Number")
        set_run(p.add_run(item))


def add_callout(doc, label, text, fill=PALE_BLUE, accent=BLUE):
    table = doc.add_table(rows=1, cols=1)
    set_table_geometry(table, [USABLE_DXA - 240])
    cell = table.cell(0, 0)
    set_cell_shading(cell, fill)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    set_run(p.add_run(f"{label}: "), bold=True, color=accent)
    set_run(p.add_run(text))
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_code(doc, code, language=""):
    table = doc.add_table(rows=1, cols=1)
    set_table_geometry(table, [USABLE_DXA - 240])
    cell = table.cell(0, 0)
    set_cell_shading(cell, "F4F6F8")
    p = cell.paragraphs[0]
    p.style = doc.styles["Code Block"]
    if language:
        set_run(p.add_run(f"{language}\n"), size=8, bold=True, color=MUTED, mono=True)
    lines = code.strip("\n").splitlines()
    for idx, line in enumerate(lines):
        run = p.add_run(line)
        set_run(run, size=9, mono=True)
        if idx < len(lines) - 1:
            run.add_break()
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_table(doc, headers, rows, widths):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    for idx, text in enumerate(headers):
        cell = table.rows[0].cells[idx]
        set_cell_shading(cell, PALE_BLUE)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        set_run(p.add_run(text), size=9.5, bold=True, color=NAVY)
    for row in rows:
        cells = table.add_row().cells
        for idx, text in enumerate(row):
            p = cells[idx].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            set_run(p.add_run(str(text)), size=9.5)
    set_table_geometry(table, widths)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def add_lesson_group(doc, title, lessons):
    doc.add_heading(title, level=2)
    add_table(
        doc,
        ["Lesson", "Topic / 主题", "Practice / 练习", "Deliverable / 产出"],
        lessons,
        [900, 2300, 3260, 2900],
    )


def page_break(doc):
    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)


def build():
    doc = Document()
    configure_styles(doc)
    add_header_footer(doc)

    # Editorial cover
    for _ in range(5):
        add_para(doc, "", after=10)
    add_para(doc, "CSAA STUDENT AI PROJECT", bold=True, color=GOLD, align=WD_ALIGN_PARAGRAPH.CENTER, after=16)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    set_run(p.add_run("AI Student Support Assistant"), size=28, bold=True, color=NAVY)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    set_run(p.add_run("双语学习手册与四周项目教案"), size=16, bold=True, color=BLUE)
    add_para(
        doc,
        "From Summer Camp Sign In/Out to Student Learning Profile",
        italic=True,
        color=MUTED,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        after=28,
    )
    add_callout(
        doc,
        "Project Chain",
        "Real School Operation → Data Collection → Structured Data → Python & API → Pandas Analysis → AI Summary → Student Learning Profile → Conversational Assistant → Human Review",
        fill=PALE_TEAL,
        accent=TEAL,
    )
    add_para(doc, "Audience: High-school students with basic Python experience", color=MUTED, align=WD_ALIGN_PARAGRAPH.CENTER, after=3)
    add_para(doc, "Format: 4 weeks · 40 guided lessons · Team of 4", color=MUTED, align=WD_ALIGN_PARAGRAPH.CENTER, after=3)
    add_para(doc, "Version 1.0 · July 2026", color=MUTED, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
    page_break(doc)

    doc.add_heading("How to Use This Manual / 使用说明", level=1)
    add_callout(
        doc,
        "Word Sidebar / 左侧导航",
        "在 Microsoft Word 中选择 View（视图）→ Navigation Pane（导航窗格）。本手册使用真实 Heading 1/2/3 样式，左侧会显示可点击的章节树；也可使用下方目录跳转。",
        fill=PALE_GOLD,
        accent=GOLD,
    )
    add_bullets(doc, [
        ("Student / 学生：", "按 Lesson 顺序完成 Try It、Check Your Work 和 Deliverable。"),
        ("Instructor / 教师：", "每周使用 Checkpoint 检查代码、数据和解释能力。"),
        ("Team / 小组：", "个人先完成基础练习，再把数据、分析、AI 和展示组合成一个原型。"),
        ("Scope / 边界：", "只使用合成或脱敏数据；不连接学校正式服务器，不开放管理员权限。"),
    ])
    doc.add_heading("Contents / 目录", level=2)
    add_bullets(doc, [
        "1–3  Project purpose, learning architecture and four-week roadmap",
        "4–9  Six technical stages: Python, files, API, Pandas, AI and chat",
        "10–14  Team roles, responsible AI, testing, deliverables and checkpoints",
        "15–17  Technical stack, glossary and reference links",
    ])

    page_break(doc)
    doc.add_heading("1. Project Purpose / 项目目标", level=1)
    add_para(
        doc,
        "本项目从真实教育管理问题出发：学校需要记录学生出勤、缺课与补课情况，整理教师反馈，并及时发现哪些学生可能需要额外学习支持。CSAA 管理系统为项目提供真实的业务场景和数据结构参考；学生将在独立的模拟环境中，学习从问题定义、数据收集与结构化、Python 编码和分析，到 AI 总结、支持建议及人工审核决策的完整链路。学生不需要重新开发或直接操作正式 CSAA 管理系统；正式系统仍由学校和开发者维护，教学项目只使用模拟数据与独立教学代码。",
    )
    add_callout(
        doc,
        "Core Idea / 核心观点",
        "没有数据和系统，AI 就没有上下文；没有真实业务问题，AI 就不知道该解决什么。AI 的价值不只是生成文字，而是把可靠数据转化为可审核的分析与行动建议。",
        fill=PALE_TEAL,
        accent=TEAL,
    )
    doc.add_heading("1.1 Main Project / 主项目", level=2)
    add_para(doc, "AI Student Support Assistant for Education Management")
    add_bullets(doc, [
        "Module 1 — Summer Camp Sign In/Out Data Collection：训练 Python、文件、JSON、Web、API、数据库与 CSV。",
        "Module 2 — Student Learning Profile：训练 Pandas 分析、教师评论总结、学习支持建议、Dashboard 与对话式查询。",
        "Final Story — Real School Operation → Data Collection → Analysis → AI Summary → Human Review。",
    ])
    doc.add_heading("1.2 Problems the Prototype Answers / 要回答的问题", level=2)
    add_bullets(doc, [
        "How is this student doing recently? / 学生最近状态如何？",
        "How many classes were attended, missed, or made up? / 出勤、缺课、补课情况如何？",
        "What learning themes appear repeatedly in teacher comments? / 评论中反复出现哪些学习主题？",
        "What has the student mastered and what needs review? / 已掌握和待复习内容是什么？",
        "What action should a teacher consider next? / 老师下一步可以考虑什么支持？",
    ])

    doc.add_heading("2. Learning Architecture / 学习架构", level=1)
    add_code(doc, """
Real School Operation
        ↓
Summer Camp Sign In / Sign Out
        ↓
JSON / CSV Structured Data
        ↓
Python Functions + Flask API
        ↓
Pandas Cleaning, Analysis, Charts
        ↓
AI Teacher-Comment Summary
        ↓
Student Learning Profile
        ↓
Conversational Student Support Assistant
        ↓
Teacher / Administrator Review
""", "SYSTEM FLOW")
    add_table(doc, ["Layer", "Technology", "Student learning outcome"], [
        ("Data collection", "Python CLI, JSON, CSV", "Turn a real action into a consistent record."),
        ("Service", "Flask, HTTP, REST-style API", "Understand requests, responses and validation."),
        ("Analysis", "Pandas, Matplotlib", "Clean, join, count, compare and visualize."),
        ("AI", "OpenAI API, prompts, structured output", "Summarize unstructured teacher text with evidence."),
        ("Product", "Dashboard / chat interface", "Make the result usable for teachers and administrators."),
        ("Governance", "Human review, privacy, evaluation", "Use AI cautiously in a student context."),
    ], [1500, 2600, 5260])

    doc.add_heading("3. Four-Week Roadmap / 四周路线", level=1)
    add_table(doc, ["Week", "Focus", "Minimum outcome", "Team checkpoint"], [
        ("Week 1", "Python foundations + sign in/out", "Working command-line prototype", "Can search, sign in, sign out, validate input."),
        ("Week 2", "Persistent data + Flask API", "JSON records and testable endpoints", "Can explain request, response and status codes."),
        ("Week 3", "Pandas + AI comment summary", "Charts and structured profile JSON", "Facts match data; summaries cite comments."),
        ("Week 4", "Chat assistant + presentation", "End-to-end demo and responsible-AI statement", "3-minute demo; every member explains one module."),
    ], [1000, 2400, 3000, 2960])
    add_callout(doc, "Study Rhythm / 学习节奏", "每周至少完成 2 个核心课；完整版本提供 10 个微课。课堂用于讲概念、调试和复盘，家庭时间用于练习与记录。", fill=PALE_GOLD, accent=GOLD)

    page_break(doc)
    doc.add_heading("4. Stage 1 — Python Foundations & CLI", level=1)
    add_para(doc, "目标：不做 UI，先用最透明的命令行建立可运行的 Summer Camp Sign In/Out。学生看到每一条输入如何变成变量、判断和记录。")
    doc.add_heading("4.1 Core Python Skills / 核心知识", level=2)
    add_bullets(doc, [
        "print(), input(), variables, data types and comments",
        "String operations: strip(), lower(), split(), title(), f-strings",
        "if / elif / else; Boolean expressions; and / or / not",
        "for and while loops; list and dictionary",
        "Sequential search, filtering and sorted(..., key=lambda ...)",
        "Functions, parameters, return values and scope",
        "datetime for current date/time and late-pickup comparison",
        "Basic file read/write, JSON load/dump and exception handling",
    ])
    doc.add_heading("4.2 Representative Code / 示例", level=2)
    add_code(doc, """
def normalize_name(first_name, last_name):
    first = first_name.strip().lower()
    last = last_name.strip().lower()
    return f"{first} {last}"

def find_student(students, full_name):
    for student in students:
        if student["search_name"] == full_name:
            return student
    return None
""", "PYTHON")
    add_callout(doc, "Teaching Point / 教学点", "搜索先使用顺序查找，学生能清楚理解算法。数据量很小时它足够；之后再讨论数据库索引为什么更快。")
    add_lesson_group(doc, "4.3 Lessons 1–8", [
        ("1", "Real problem & program flow", "Draw input → process → output", "Flowchart"),
        ("2", "Variables and input", "Collect first/last name", "Name input script"),
        ("3", "String normalization", "Handle spaces and capitalization", "normalize_name()"),
        ("4", "Lists and dictionaries", "Represent 10 students", "students list"),
        ("5", "Conditions", "Choose Sign In or Sign Out", "Status rules"),
        ("6", "Loops and search", "Find a student by name", "find_student()"),
        ("7", "Functions and datetime", "Record current time", "Reusable functions"),
        ("8", "CLI integration", "Run a complete session", "Version 1 CLI"),
    ])
    doc.add_heading("4.4 Stage Acceptance / 验收", level=2)
    add_bullets(doc, [
        "The program handles capitalization and extra spaces.",
        "An unknown student produces a clear message and no record.",
        "A student cannot sign out before signing in.",
        "The student can explain why a function returns a value.",
    ])

    page_break(doc)
    doc.add_heading("5. Stage 2 — Persistent JSON/CSV Data", level=1)
    add_para(doc, "目标：程序关闭后数据仍存在。学生把内存变量升级为结构化文件，并学习唯一 ID、重复操作、时间规则和数据质量。")
    doc.add_heading("5.1 Data Files / 数据文件", level=2)
    add_table(doc, ["File", "Purpose", "Key fields"], [
        ("students.json", "Student directory", "student_id, first_name, last_name, default_room"),
        ("attendance.json", "Daily sign in/out events", "attendance_id, student_id, date, sign_in_time, sign_out_time, status"),
        ("comments.json", "Teacher comments", "comment_id, student_id, course_id, lesson_date, comment"),
        ("makeups.json", "Absence and makeup links", "student_id, original_date, makeup_date, status"),
        ("attendance.csv", "Human-readable export", "Same attendance fields in rows/columns"),
    ], [1800, 2800, 4760])
    doc.add_heading("5.2 JSON Read and Write / 文件读写", level=2)
    add_code(doc, """
import json
from pathlib import Path

DATA_FILE = Path("data/attendance.json")

def load_records():
    if not DATA_FILE.exists():
        return []
    with DATA_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)

def save_records(records):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    with DATA_FILE.open("w", encoding="utf-8") as file:
        json.dump(records, file, indent=2, ensure_ascii=False)
""", "PYTHON")
    doc.add_heading("5.3 Business Rules / 业务规则", level=2)
    add_bullets(doc, [
        "student_id is stable; names can be duplicated or corrected.",
        "One student has at most one daily attendance record.",
        "A second Sign In returns a conflict instead of creating a duplicate.",
        "Sign Out updates the existing record; it does not create another row.",
        "Sign-out after 4:30 PM can set late_pickup = true and show the fee notice.",
        "Invalid or incomplete rows are rejected before saving.",
    ])
    doc.add_heading("5.4 Where the Real Difficulty Is / 真正的难点", level=2)
    add_para(
        doc,
        "这一阶段的单个 Python 知识点并不复杂。真正的学习价值，是把简单函数组合成一个在重复操作、错误输入和程序重启后仍能保持数据正确的小系统。",
    )
    add_table(doc, ["Level", "What students learn", "Typical question"], [
        ("1. Python syntax / 基础语法", "Modules, pathlib, JSON and CSV", "Can the program read and save a file?"),
        ("2. Business rules / 业务规则", "Unique IDs, duplicate prevention and status transitions", "What exactly counts as a repeated Sign In?"),
        ("3. Data consistency / 数据一致性", "Validate, update, save and confirm as one reliable flow", "Can a failed save still display success?"),
    ], [2200, 3960, 3200])
    add_callout(
        doc,
        "Engineering Mindset / 工程思维",
        "写出能运行一次的代码不难；让同名学生、重复签到、未签到先签退、文件损坏和程序重启等情况都得到正确处理，才是本阶段的核心。",
        fill=PALE_GOLD,
        accent=GOLD,
    )
    add_code(doc, """
Input student
→ Find one stable student_id
→ Find today's attendance record
→ Validate the current status
→ Apply Sign In or Sign Out
→ Save the file
→ Read back and confirm
→ Display success only after persistence succeeds
""", "RELIABLE DATA FLOW")
    add_lesson_group(doc, "5.5 Lessons 9–16", [
        ("9", "Modules and pathlib", "Separate file-path and data helpers", "data_store.py"),
        ("10", "JSON loading", "Handle missing, empty and invalid files", "Reliable load_records()"),
        ("11", "JSON saving", "Persist, reopen and verify a record", "Verified save_records()"),
        ("12", "Unique IDs", "Distinguish duplicate names safely", "Stable attendance_id"),
        ("13", "Duplicate prevention", "Define and test repeated Sign In", "Conflict rule"),
        ("14", "Update on Sign Out", "Validate status and modify today's row", "One completed record"),
        ("15", "CSV export", "Write consistent headers, dates and rows", "attendance.csv"),
        ("16", "Validation and tests", "Test normal, repeated and invalid flows", "Reliable Version 2 CLI"),
    ])

    page_break(doc)
    doc.add_heading("6. Stage 3 — Flask API & Mock Integration", level=1)
    add_callout(doc, "API is not AI", "API 是系统之间传递数据的约定；AI 是分析或生成能力。本教学项目先用独立 Mock/API 练习，不连接学校正式系统。", fill=PALE_GOLD, accent=GOLD)
    doc.add_heading("6.1 Vocabulary / 术语", level=2)
    add_bullets(doc, [
        "Server, host, port and route",
        "Endpoint, HTTP method, request and response",
        "Path parameter, query parameter and JSON body",
        "Validation, service function and error handler",
        "API contract: inputs, outputs, status codes and examples",
    ])
    doc.add_heading("6.2 Endpoint Contract / 接口约定", level=2)
    add_table(doc, ["Method", "Endpoint", "Purpose", "Success"], [
        ("GET", "/api/students", "List students", "200"),
        ("GET", "/api/students/<id>", "Get one student", "200 / 404"),
        ("GET", "/api/students?name=emma", "Search students", "200"),
        ("POST", "/api/sign-in", "Create today's attendance", "201 / 409"),
        ("POST", "/api/sign-out", "Complete today's attendance", "200 / 400"),
        ("POST", "/api/chat", "Ask about one student's profile", "200 / 400"),
    ], [1000, 2600, 3900, 1860])
    doc.add_heading("6.3 HTTP Status Codes / 状态码", level=2)
    add_table(doc, ["Code", "Meaning", "Example"], [
        ("200", "OK", "Search or Sign Out succeeded"),
        ("201", "Created", "Sign In created a record"),
        ("400", "Bad Request", "Required field missing"),
        ("404", "Not Found", "Student ID does not exist"),
        ("409", "Conflict", "Student already signed in"),
        ("500", "Server Error", "Unexpected failure; log and investigate"),
    ], [1000, 2600, 5760])
    add_code(doc, """
from flask import Flask, jsonify, request

app = Flask(__name__)

@app.post("/api/sign-in")
def sign_in():
    payload = request.get_json(silent=True) or {}
    student_id = payload.get("student_id")
    if not student_id:
        return jsonify({"error": "student_id is required"}), 400
    record = attendance_service.sign_in(student_id)
    return jsonify(record), 201
""", "PYTHON / FLASK")
    add_lesson_group(doc, "6.4 Lessons 17–24", [
        ("17", "Flask app and route", "Run localhost server", "Hello API"),
        ("18", "GET + JSON response", "Return students", "/api/students"),
        ("19", "Parameters and search", "Find by ID/name", "Search endpoint"),
        ("20", "POST request body", "Receive JSON", "Sign-in endpoint"),
        ("21", "Status codes", "Return 400/404/409", "Clear errors"),
        ("22", "Service separation", "Move logic outside routes", "Service module"),
        ("23", "API testing", "Use PowerShell/curl/test client", "Test evidence"),
        ("24", "API contract", "Document every endpoint", "API specification"),
    ])

    page_break(doc)
    doc.add_heading("7. Stage 4 — Pandas Data Analysis", level=1)
    add_para(doc, "目标：用已有 JSON/CSV 回答可以验证的问题。Pandas 负责确定性事实：计数、比例、排序、合并和图表；这一步不是机器学习。")
    doc.add_heading("7.1 Research Questions / 分析问题", level=2)
    add_bullets(doc, [
        "Which students missed the most classes?",
        "Which level or course has the highest absence rate?",
        "Which makeup lessons are still pending?",
        "Do students with more absences show slower progress in the sample?",
        "Which students have too little evidence for a reliable conclusion?",
    ])
    doc.add_heading("7.2 Core Pandas Skills / 核心技能", level=2)
    add_bullets(doc, [
        "DataFrame, read_json(), read_csv(), head(), info(), shape",
        "Filtering with Boolean conditions",
        "isna(), fillna(), drop_duplicates(), to_datetime()",
        "sort_values(), value_counts(), groupby() and agg()",
        "merge() using student_id rather than student_name",
        "Computed metrics: attendance rate and makeup completion rate",
        "Matplotlib bar charts; CSV/Excel export",
    ])
    add_code(doc, """
import pandas as pd

attendance = pd.read_json("data/attendance.json")
students = pd.read_json("data/students.json")

summary = (
    attendance.groupby("student_id")
    .agg(total_lessons=("status", "size"),
         attended=("status", lambda s: (s == "present").sum()),
         absent=("status", lambda s: (s == "absent").sum()))
    .reset_index()
)
summary["attendance_rate"] = summary["attended"] / summary["total_lessons"]
profiles = students.merge(summary, on="student_id", how="left")
""", "PYTHON / PANDAS")
    add_callout(doc, "Small-Data Warning / 小样本提醒", "10 个模拟学生适合练习流程、测试规则和展示原型，但不适合声称已经训练出可靠预测模型。分析结果必须描述为 sample observation，不是对真实学生的定论。", fill=PALE_RED, accent="B42318")
    add_lesson_group(doc, "7.3 Lessons 25–32", [
        ("25", "Load and inspect", "Read JSON into DataFrames", "Data audit"),
        ("26", "Clean data", "Missing/duplicate/date fixes", "Clean dataset"),
        ("27", "Filter and sort", "Find absent/pending records", "Query results"),
        ("28", "Counts and rates", "Calculate attendance rate", "Metrics table"),
        ("29", "Groupby analysis", "Compare course/level", "Grouped summary"),
        ("30", "Merge datasets", "Join by student_id", "Student analysis table"),
        ("31", "Visualize", "Create bar charts", "Two charts"),
        ("32", "Interpret responsibly", "Separate fact/inference", "Analysis memo"),
    ])

    page_break(doc)
    doc.add_heading("8. Stage 5 — AI Student Learning Profile", level=1)
    add_para(doc, "目标：把教师评论等非结构化文本转换为结构化、可审核的学习摘要，再与 Pandas 计算的事实合并。AI 不负责重算出勤率，也不能诊断、贴标签或替代教师。")
    doc.add_heading("8.1 Division of Responsibility / 分工边界", level=2)
    add_table(doc, ["Task", "Best tool", "Reason"], [
        ("Attendance totals and rates", "Pandas / rules", "Deterministic and testable"),
        ("Pending makeup status", "Database / rules", "Must match exact records"),
        ("Themes in teacher comments", "LLM", "Unstructured language"),
        ("Parent-friendly draft", "LLM + human review", "Tone and synthesis"),
        ("Final support decision", "Teacher / administrator", "Requires context and accountability"),
    ], [3000, 2200, 4160])
    doc.add_heading("8.2 Structured Output / 结构化输出", level=2)
    add_code(doc, """
{
  "student_id": "S-001",
  "mastered": ["loops"],
  "needs_review": ["debugging"],
  "evidence": [
    "Teacher comment on 2026-07-15: needs help debugging"
  ],
  "next_step": "Complete one guided debugging exercise.",
  "parent_summary": "The student is progressing with loops and would benefit from more debugging practice.",
  "human_review_status": "pending"
}
""", "JSON")
    doc.add_heading("8.3 Prompt Design / 提示词设计", level=2)
    add_code(doc, """
You are assisting a teacher. Use only the supplied records.
Do not diagnose, rank, or label the student.
Separate facts from suggestions.
Every learning claim must include evidence from a teacher comment.
Return the required JSON structure.

STUDENT FACTS:
{pandas_summary}

TEACHER COMMENTS:
{teacher_comments}
""", "PROMPT")
    doc.add_heading("8.4 OpenAI API Practice / API 练习", level=2)
    add_bullets(doc, [
        "Keep the API key in an environment variable; never commit it to Git.",
        "Use the Responses API and request structured output.",
        "Validate the response with a schema (for example, Pydantic).",
        "Save the result as profile JSON with generation time and review status.",
        "Compare prompt versions A/B/C using the same test comments.",
    ])
    add_lesson_group(doc, "8.5 Lessons 33–40", [
        ("33", "Structured vs unstructured data", "Classify fields/comments", "Data map"),
        ("34", "Manual comment extraction", "Find mastered/review/evidence", "Gold example"),
        ("35", "Prompt version A", "Generate a basic summary", "First output"),
        ("36", "Prompt constraints", "Block unsupported claims", "Prompt B"),
        ("37", "Structured output", "Validate JSON/Pydantic", "Schema"),
        ("38", "Combine data + comments", "Build model input", "AI input package"),
        ("39", "Evaluation and human review", "Score accuracy/evidence/tone", "Review sheet"),
        ("40", "Learning profile", "Save final profile JSON", "Profile prototype"),
    ])

    page_break(doc)
    doc.add_heading("9. Stage 6 — Conversational Student Support Assistant", level=1)
    add_para(doc, "最终呈现可以是一个简洁对话框。老师用自然语言提问，系统识别学生和意图，调用受控的数据函数，再生成有证据的回答。对话框只是入口，真正重要的是后面的检索、权限、规则和审核。")
    doc.add_heading("9.1 Example Conversation / 对话示例", level=2)
    add_callout(doc, "Teacher", "How is Emma doing, and does she need a makeup lesson?", fill="F4F6F8", accent=NAVY)
    add_callout(doc, "Assistant", "Emma attended 8 of 10 recorded lessons. One absence has a pending makeup. Recent comments show progress with loops and repeated difficulty with debugging. Suggested next step: confirm the pending makeup and assign one guided debugging exercise. Sources: attendance records and comments dated July 8 and July 15. Teacher review required.", fill=PALE_TEAL, accent=TEAL)
    doc.add_heading("9.2 Controlled Backend Functions / 受控工具", level=2)
    add_bullets(doc, [
        "get_student(student_id or name)",
        "get_attendance(student_id, date_range)",
        "get_makeup_status(student_id)",
        "get_teacher_comments(student_id, course_id)",
        "get_learning_profile(student_id)",
    ])
    doc.add_heading("9.3 Chat Flow / 对话流程", level=2)
    add_numbered(doc, [
        "Identify the student; ask for clarification when names are ambiguous.",
        "Identify intent: attendance, makeup, comments, profile or next step.",
        "Retrieve only the minimum necessary records through approved functions.",
        "Calculate exact facts with code and rules.",
        "Use AI only to summarize or phrase a cautious suggestion.",
        "Show evidence and the data period used.",
        "Require teacher/administrator review before action or parent sharing.",
    ])
    doc.add_heading("9.4 Conversation State & Roles / 上下文和权限", level=2)
    add_bullets(doc, [
        "Store current_student_id in short-lived session context; do not rely only on a name.",
        "Teacher: view assigned students, attendance and comments; write comments.",
        "Administrator: broader search and operational decisions.",
        "Parent-facing answers: only that parent's children and approved summaries.",
        "No model receives unrestricted database or administrator access.",
    ])

    doc.add_heading("10. Team of Four / 四人分工", level=1)
    add_table(doc, ["Student role", "Primary ownership", "Key deliverable", "Core lesson"], [
        ("1. Data & SQL/API", "Fields, IDs, JSON, API contract", "Clean dataset + endpoint tests", "AI begins with structured data."),
        ("2. Python Analysis", "Cleaning, metrics, charts", "Notebook + evidence tables", "Analyze before predicting."),
        ("3. AI Comment Summary", "Prompts, schema, evaluation", "Profile JSON + review sheet", "AI handles unstructured text."),
        ("4. Product & Presentation", "Chat/dashboard and story", "Usable demo + slides", "An AI project must become a usable product."),
    ], [1900, 2600, 2500, 2360])
    add_callout(doc, "Team Rule / 小组规则", "每位学生负责一个主模块，但必须能解释整条链路。最终演示不能由一个人包办；每人讲 30–45 秒并回答一个技术问题。", fill=PALE_GOLD, accent=GOLD)

    doc.add_heading("11. Responsible AI & Privacy / 负责任 AI", level=1)
    add_bullets(doc, [
        "Use synthetic or properly anonymized data only.",
        "Do not include real parent contacts, payment details or administrator credentials.",
        "Do not infer disability, diagnosis, personality, family situation or protected traits.",
        "Do not label a student as “weak,” “lazy,” or “high risk.” Describe observable evidence.",
        "AI suggestions are drafts; teachers and administrators make final decisions.",
        "Parent-facing language must be accurate, cautious, constructive and approved.",
        "Log which records were used, which prompt/model version was used, and who reviewed the result.",
        "API keys stay in environment variables and are never placed in code, documents or Git.",
    ])
    add_callout(doc, "Required Statement", "The AI assistant provides learning support suggestions, but final decisions should always be reviewed by teachers or administrators.", fill=PALE_RED, accent="B42318")

    doc.add_heading("12. Testing & Evaluation / 测试与评估", level=1)
    doc.add_heading("12.1 Functional Test Cases / 功能测试", level=2)
    add_bullets(doc, [
        "Name search handles capitalization, spaces, duplicate names and unknown students.",
        "Repeated Sign In is blocked; Sign Out without Sign In is blocked.",
        "JSON remains valid after restart; CSV headers and dates are correct.",
        "API returns expected JSON and 200/201/400/404/409 codes.",
        "Pandas totals match manual counting for at least three students.",
        "AI summary contains no skill claim without comment evidence.",
        "Chat clarifies ambiguous names and does not expose another student's data.",
    ])
    doc.add_heading("12.2 AI Output Rubric / AI 输出评分", level=2)
    add_table(doc, ["Criterion", "Excellent", "Needs revision", "Points"], [
        ("Factual accuracy", "All facts match records", "Any incorrect count/date/status", "20"),
        ("Evidence", "Every learning claim is supported", "Unsupported or invented claim", "20"),
        ("Usefulness", "Specific, feasible next step", "Generic or irrelevant advice", "15"),
        ("Tone", "Constructive and parent-safe", "Negative label or overconfidence", "15"),
        ("Privacy", "Minimum data, no PII leakage", "Sensitive data exposed", "15"),
        ("Human review", "Review status and reviewer clear", "Presented as final decision", "15"),
    ], [1900, 3200, 3260, 1000])

    doc.add_heading("13. Final Deliverables / 最终交付", level=1)
    add_bullets(doc, [
        "A command-line Summer Camp Sign In/Out application",
        "students.json, attendance.json/CSV, comments.json and makeups.json",
        "A documented Flask API or Mock API",
        "A Pandas notebook with data cleaning, metrics and charts",
        "A structured AI comment summary and Student Learning Profile JSON",
        "A simple conversational assistant or profile dashboard",
        "A Responsible AI statement and test/evaluation evidence",
        "A 5–8 slide English presentation and a 3-minute team demo",
    ])
    doc.add_heading("13.1 Presentation Story / 汇报结构", level=2)
    add_numbered(doc, [
        "The real school operation problem",
        "How data is collected",
        "How records are structured and validated",
        "How Python/Pandas finds reliable facts",
        "Why teacher comments need language AI",
        "How the Student Learning Profile is generated",
        "How the conversational assistant retrieves evidence",
        "How privacy and human review keep the system responsible",
    ])

    doc.add_heading("14. Instructor Checkpoints / 教师检查点", level=1)
    add_table(doc, ["Checkpoint", "Student must demonstrate", "Instructor question"], [
        ("Week 1", "Working CLI and clear control flow", "Why normalize a name before search?"),
        ("Week 2", "Persistent records and API tests", "Why use student_id instead of name?"),
        ("Week 3", "Correct metrics and evidence-based summary", "Which parts are facts and which are suggestions?"),
        ("Week 4", "End-to-end demo and review safeguards", "What happens when the AI is uncertain?"),
    ], [1500, 4000, 3860])

    doc.add_heading("15. Technical Stack / 技术栈", level=1)
    add_table(doc, ["Tool", "Practical use in this project", "Depth required"], [
        ("Python", "Logic, files, functions, validation", "Core"),
        ("JSON / CSV", "Portable structured data", "Core"),
        ("Flask", "Small teaching API", "Introductory"),
        ("HTTP / REST concepts", "Request, response, status code", "Introductory"),
        ("Pandas", "Cleaning, joining, metrics", "Core"),
        ("Matplotlib", "Simple evidence charts", "Introductory"),
        ("SQL", "Query concepts and grouped counts", "Introductory"),
        ("Pydantic", "Validate AI structured output", "Guided template"),
        ("OpenAI Responses API", "Teacher-comment summary", "Guided template"),
        ("Git / GitHub", "Version history and teamwork", "Basic workflow"),
    ], [1800, 4900, 2660])

    doc.add_heading("16. Glossary / 术语表", level=1)
    add_table(doc, ["Term", "Plain-English meaning / 简明解释"], [
        ("Algorithm", "A step-by-step method for solving a problem / 解决问题的步骤方法"),
        ("API", "A contract that lets software exchange data / 软件交换数据的约定"),
        ("DataFrame", "A table-like structure used by Pandas / Pandas 中的表格结构"),
        ("Endpoint", "One API address for one capability / 一个接口功能的地址"),
        ("Feature", "An input variable used for analysis or a model / 分析或模型使用的输入变量"),
        ("Inference", "A conclusion drawn from evidence; not always a fact / 根据证据作出的推断"),
        ("JSON", "A structured text format using keys and values / 键值结构文本格式"),
        ("LLM", "A language model used to understand or generate text / 处理语言的模型"),
        ("Mock API", "A safe practice interface that imitates a real API / 模拟真实接口的教学接口"),
        ("Prompt", "Instructions and context sent to an AI model / 给 AI 的指令和上下文"),
        ("Schema", "A definition of required fields and types / 字段与类型的结构约定"),
        ("Structured output", "Model output that follows a fixed schema / 符合固定结构的模型输出"),
    ], [2200, 7160])

    doc.add_heading("17. Reference Links / 学习资料", level=1)
    add_bullets(doc, [
        "Python Tutorial — https://docs.python.org/3/tutorial/",
        "Pandas Getting Started — https://pandas.pydata.org/docs/getting_started/",
        "Flask Quickstart — https://flask.palletsprojects.com/en/stable/quickstart/",
        "Matplotlib Tutorials — https://matplotlib.org/stable/tutorials/",
        "OpenAI Developer Quickstart — https://developers.openai.com/api/docs/quickstart",
        "OpenAI Text Generation Guide — https://developers.openai.com/api/docs/guides/text",
        "OpenAI Structured Outputs — https://developers.openai.com/api/docs/guides/structured-outputs",
        "OpenAI Safety Best Practices — https://developers.openai.com/api/docs/guides/safety-best-practices",
        "OpenAI Under-18 API Guidance — https://developers.openai.com/api/docs/guides/safety-checks/under-18-api-guidance",
    ])
    add_callout(doc, "Local Practice Dataset", "本地 AI 测试分支包含 10 名合成学生，以及 outputs/ai_project/ai_student_learning_profile_10.json。该文件适合课堂练习，不包含正式服务器或真实学生数据。", fill=PALE_TEAL, accent=TEAL)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
