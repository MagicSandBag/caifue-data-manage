import re
from typing import Optional

import openpyxl


def _clean_text(value) -> str:
    if value is None:
        return ""
    return str(value).strip().lstrip("\t")


def _to_int(value) -> int:
    if value is None or value == "":
        return 0
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    text = _clean_text(value)
    try:
        return int(float(text))
    except ValueError:
        return 0


def normalize_phone(value) -> str:
    text = _clean_text(value)
    if not text:
        return ""
    digits = re.sub(r"\D", "", text)
    if len(digits) >= 11:
        return digits[-11:]
    return text


def _valid_phone_key(value) -> str:
    phone = normalize_phone(value)
    return phone if re.fullmatch(r"1\d{10}", phone) else ""


def _build_header_index(header_row: tuple) -> dict[str, int]:
    return {_clean_text(cell): idx for idx, cell in enumerate(header_row) if _clean_text(cell)}


def _get_by_header(row: tuple, headers: dict[str, int], names: list[str], fallback_index: int | None = None):
    for name in names:
        idx = headers.get(name)
        if idx is not None and idx < len(row):
            return row[idx]
    if fallback_index is not None and fallback_index < len(row):
        return row[fallback_index]
    return None


def parse_xlsx(filepath: str) -> list[dict]:
    """Parse Xiaoe live-user xlsx exports into normalized live rows."""
    wb = openpyxl.load_workbook(filepath, data_only=True)
    ws = wb[wb.sheetnames[0]]
    all_rows = list(ws.iter_rows(values_only=True))
    if not all_rows:
        wb.close()
        return []

    headers = _build_header_index(all_rows[0])
    has_header = "用户昵称" in headers or "账户绑定手机号" in headers
    data_rows = all_rows[1:] if has_header else all_rows

    rows = []
    for row in data_rows:
        name = _clean_text(_get_by_header(row, headers, ["用户昵称"], 1))
        if not row or not name:
            continue

        account_phone = _get_by_header(row, headers, ["账户绑定手机号"], 4)
        collected_phone = _get_by_header(row, headers, ["最近采集手机号"], 5)
        phone = normalize_phone(account_phone) or normalize_phone(collected_phone)

        record = {
            "name": name,
            "real_name": _clean_text(_get_by_header(row, headers, ["姓名"], 7)),
            "phone": phone,
            "status": _clean_text(_get_by_header(row, headers, ["状态"], 12)),
            "stay_sec": _to_int(_get_by_header(row, headers, ["直播间停留时长(秒)"], 13)),
            "stay_text": _clean_text(_get_by_header(row, headers, ["直播间停留时长"], 14)),
            "total_sec": _to_int(_get_by_header(row, headers, ["累计观看时长(秒)"], 15)),
            "total_text": _clean_text(_get_by_header(row, headers, ["累计观看时长"], 16)),
            "live_sec": _to_int(_get_by_header(row, headers, ["直播观看时长(秒)"], 17)),
            "live_text": _clean_text(_get_by_header(row, headers, ["直播观看时长"], 18)),
            "replay_sec": _to_int(_get_by_header(row, headers, ["回放观看时长(秒)"], 19)),
            "replay_text": _clean_text(_get_by_header(row, headers, ["回放观看时长"], 20)),
            "first_enter": _clean_text(_get_by_header(row, headers, ["首次进入时间"], 21)) or None,
            "last_enter": _clean_text(_get_by_header(row, headers, ["最近进入时间"], 22)) or None,
            "view_source": _clean_text(_get_by_header(row, headers, ["来源渠道", "观看来源"], 6)),
            "is_reserved": _clean_text(_get_by_header(row, headers, ["是否预约"], 24)),
            "is_attended": _clean_text(_get_by_header(row, headers, ["是否到课"], 25)),
            "comments": _to_int(_get_by_header(row, headers, ["评论次数"], 26)),
        }
        rows.append(record)

    wb.close()
    return rows


def parse_course_name_from_filename(filename: str) -> tuple[str, Optional[str]]:
    match = re.search(r"《(\d+)\+(.+?)》", filename)
    if match:
        return match.group(1), match.group(2)
    return "", filename


def match_students(parsed_rows: list[dict], existing_students: list[dict]) -> list[dict]:
    """
    Match live rows to channel students.

    Xiaoe live exports provide the account-bound phone, so `account_no` takes
    priority. `phone` remains the fallback because some student sheets only
    have order phone.
    """
    account_phone_map = {}
    order_phone_map = {}
    name_map = {}

    for student in existing_students:
        account_phone = _valid_phone_key(student.get("account_no"))
        order_phone = _valid_phone_key(student.get("phone"))
        if account_phone:
            account_phone_map.setdefault(account_phone, student)
        if order_phone:
            order_phone_map.setdefault(order_phone, student)
        parent_name = student.get("parent_name")
        if parent_name:
            name_map[parent_name] = student

    for row in parsed_rows:
        matched = None
        row_phone = _valid_phone_key(row.get("phone"))

        if row_phone and row_phone in account_phone_map:
            matched = account_phone_map[row_phone]
        elif row_phone and row_phone in order_phone_map:
            matched = order_phone_map[row_phone]
        elif row.get("real_name") and row["real_name"] in name_map:
            matched = name_map[row["real_name"]]
        elif row.get("name") and row["name"] in name_map:
            matched = name_map[row["name"]]
        else:
            for student in existing_students:
                parent_name = student.get("parent_name", "")
                if parent_name and (
                    parent_name in row.get("name", "")
                    or parent_name in row.get("real_name", "")
                ):
                    matched = student
                    break

        if matched:
            row["match_status"] = "matched"
            row["matched_student_id"] = matched["id"]
        else:
            row["match_status"] = "new"
            row["matched_student_id"] = None

    return parsed_rows
