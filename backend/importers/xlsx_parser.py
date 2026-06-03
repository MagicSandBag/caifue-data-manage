import openpyxl
import re
from typing import Optional


def parse_xlsx(filepath: str) -> list[dict]:
    """解析小鹅通导出的直播用户列表 xlsx，返回标准化的行数据。

    xlsx 列布局（0-indexed）:
      [1] 用户昵称, [5] 账户绑定手机号, [8] 姓名, [11] 状态,
      [12] 直播间停留时长(秒), [13] 直播间停留时长,
      [14] 累计观看时长(秒), [15] 累计观看时长,
      [16] 直播观看时长(秒), [17] 直播观看时长,
      [18] 回放观看时长(秒), [19] 回放观看时长,
      [20] 首次进入时间, [21] 最近进入时间,
      [22] 观看来源, [23] 是否预约, [24] 是否到课, [25] 评论次数
    """
    wb = openpyxl.load_workbook(filepath)
    ws = wb[wb.sheetnames[0]]
    rows = []
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True):
        if not row or not row[1]:
            continue
        phone = ""
        if row[5]:
            phone = str(row[5]).strip().lstrip("\t")
        record = {
            "name": str(row[1]).strip(),
            "real_name": str(row[8]).strip() if row[8] else "",
            "phone": phone,
            "status": str(row[11]).strip() if row[11] else "",
            "stay_sec": int(row[12]) if row[12] and str(row[12]).isdigit() else 0,
            "stay_text": str(row[13]).strip() if row[13] else "",
            "total_sec": int(row[14]) if row[14] and str(row[14]).isdigit() else 0,
            "total_text": str(row[15]).strip() if row[15] else "",
            "live_sec": int(row[16]) if row[16] and str(row[16]).isdigit() else 0,
            "live_text": str(row[17]).strip() if row[17] else "",
            "replay_sec": int(row[18]) if row[18] and str(row[18]).isdigit() else 0,
            "replay_text": str(row[19]).strip() if row[19] else "",
            "first_enter": str(row[20]).strip().lstrip("\t") if row[20] else None,
            "last_enter": str(row[21]).strip().lstrip("\t") if row[21] else None,
            "view_source": str(row[22]).strip() if row[22] else "",
            "is_reserved": str(row[23]).strip() if row[23] else "",
            "is_attended": str(row[24]).strip() if row[24] else "",
            "comments": int(row[25]) if row[25] and str(row[25]).isdigit() else 0,
        }
        rows.append(record)
    wb.close()
    return rows


def parse_course_name_from_filename(filename: str) -> tuple[str, Optional[str]]:
    """从文件名解析课程序号和名称。"""
    match = re.match(r'《(\d+)\+(.+?)》', filename)
    if match:
        return match.group(1), match.group(2)
    return "", filename


def match_students(parsed_rows: list[dict], existing_students: list[dict]) -> list[dict]:
    """
    将解析出的行数据与已有学员匹配。
    existing_students format: [{"id": int, "phone": str, "parent_name": str}, ...]

    匹配策略（按优先级）：
    1. 手机号精确匹配
    2. parent_name 精确匹配（real_name 或 name）
    3. parent_name 包含匹配
    """
    phone_map = {s["phone"]: s for s in existing_students if s.get("phone")}
    name_map = {}
    for s in existing_students:
        if s.get("parent_name"):
            name_map[s["parent_name"]] = s

    for row in parsed_rows:
        matched = None

        # 1. Phone exact match
        phone = row.get("phone", "")
        if phone and phone in phone_map:
            matched = phone_map[phone]
        # 2. Real name / name exact match against parent_name
        elif row.get("real_name") and row["real_name"] in name_map:
            matched = name_map[row["real_name"]]
        elif row.get("name") and row["name"] in name_map:
            matched = name_map[row["name"]]
        # 3. Name contains parent_name
        else:
            for s in existing_students:
                pn = s.get("parent_name", "")
                if pn and (pn in row.get("name", "") or pn in row.get("real_name", "")):
                    matched = s
                    break

        if matched:
            row["match_status"] = "matched"
            row["matched_student_id"] = matched["id"]
        else:
            row["match_status"] = "new"
            row["matched_student_id"] = None

    return parsed_rows
