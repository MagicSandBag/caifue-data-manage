import csv
import re
import io
from typing import Optional


def parse_duration(duration_str: str) -> int:
    """将中文时长字符串解析为秒数。

    示例: "58分钟8秒" → 3488, "1小时11分钟51秒" → 4311, "2小时" → 7200
    """
    if not duration_str:
        return 0
    duration_str = duration_str.strip()
    # 去除前导 tab
    duration_str = duration_str.lstrip("\t")
    hours = minutes = seconds = 0

    h_match = re.search(r'(\d+)小时', duration_str)
    if h_match:
        hours = int(h_match.group(1))

    m_match = re.search(r'(\d+)分钟', duration_str)
    if m_match:
        minutes = int(m_match.group(1))

    s_match = re.search(r'(\d+)秒', duration_str)
    if s_match:
        seconds = int(s_match.group(1))

    return hours * 3600 + minutes * 60 + seconds


def parse_progress(progress_str: str) -> int:
    """将百分比字符串解析为整数。

    示例: "100%" → 100, "66%" → 66, "0%" → 0
    """
    if not progress_str:
        return 0
    progress_str = progress_str.strip().lstrip("\t")
    match = re.match(r'(\d+)', progress_str)
    return int(match.group(1)) if match else 0


def parse_csv(content: bytes, filename: str = "") -> list[dict]:
    """解析小鹅通 CSV 导出文件，自动检测格式。

    支持两种格式：
    - 视频任务学员播放记录（录播）：含 播放进度、累计播放时长（秒）、上次播放时间
    - 直播任务学员观看记录（直播）：含 累计观看时长、完成时间
    """
    text = content.decode('utf-8-sig')
    reader = csv.DictReader(io.StringIO(text))

    # 检测是否为视频任务格式（录播）
    fieldnames = [f.strip() for f in (reader.fieldnames or [])]
    is_video_task = "播放进度" in fieldnames

    rows = []
    for r in reader:
        if is_video_task:
            row = _parse_video_task_row(r)
        else:
            row = _parse_live_task_row(r)

        if row:
            rows.append(row)

    return rows


def _parse_video_task_row(r: dict) -> Optional[dict]:
    """解析视频任务（录播）CSV 行。"""
    phone = (r.get("手机号码") or "").strip().lstrip("\t")
    nickname = (r.get("微信昵称") or "").strip()
    status = (r.get("参与状态") or "").strip()
    duration_text = (r.get("累计播放时长") or "").strip().lstrip("\t")
    duration_sec_str = (r.get("累计播放时长（秒）") or "0").strip().lstrip("\t")
    progress_str = (r.get("播放进度") or "0").strip()
    last_play_time = (r.get("上次播放时间") or "").strip().lstrip("\t")
    remark_name = (r.get("备注名") or "").strip().lstrip("\t")

    if not nickname and not phone:
        return None

    # 清理 "--" 占位符
    if last_play_time == "--" or last_play_time == "":
        last_play_time = None

    # 优先用预计算的秒数，降级用文本解析
    try:
        duration_sec = int(duration_sec_str) if duration_sec_str else 0
    except ValueError:
        duration_sec = parse_duration(duration_text)

    progress = parse_progress(progress_str)

    # 按参与状态强制修正进度
    if status == "已完成":
        progress = 100
    elif status == "未参与":
        progress = 0

    return {
        "name": nickname,
        "phone": phone,
        "user_status": status,
        "duration_sec": duration_sec,
        "duration_text": duration_text,
        "progress": progress,
        "last_play_time": last_play_time,
        "completion_status": status,
        "remark_name": remark_name or None,
        "format": "recorded",
    }


def _parse_live_task_row(r: dict) -> Optional[dict]:
    """解析直播任务 CSV 行（原有逻辑）。"""
    phone = (r.get("手机号码") or "").strip().lstrip("\t")
    nickname = (r.get("微信昵称") or "").strip()
    status = (r.get("参与状态") or "").strip()
    duration_str = (r.get("累计观看时长") or "").strip()
    completion_time = (r.get("完成时间") or "").strip().lstrip("\t")

    if not nickname and not phone:
        return None

    if completion_time == "--" or completion_time == "":
        completion_time = None

    return {
        "name": nickname,
        "phone": phone,
        "user_status": status,
        "duration_sec": parse_duration(duration_str),
        "duration_text": duration_str,
        "completion_time": completion_time or None,
        "completion_status": status,
        "progress": 0,
        "last_play_time": completion_time or None,
        "format": "live",
    }


def parse_course_name_from_csv_filename(filename: str) -> tuple[str, Optional[str]]:
    """从 CSV 文件名解析课程序号和名称。

    示例: "...-01+儿童财商教育入门与启发_直播任务学员观看记录..." → ("01", "儿童财商教育入门与启发")
    示例: "...-第四讲：责任感的养成（支出模型2）_视频任务..." → ("", "第四讲：责任感的养成（支出模型2）")
    """
    # 先尝试 "数字+名称" 格式
    match = re.search(r'(\d{2})\+(.+?)_', filename)
    if match:
        return match.group(1), match.group(2)

    # 再尝试 "讲名" 格式（如 "第四讲：xxx"）
    match = re.search(r'-(第[一二三四五六七八九十]+讲[：:].+?)_', filename)
    if match:
        return "", match.group(1)

    return "", filename


def match_csv_students(parsed_rows: list[dict], existing_students: list[dict]) -> list[dict]:
    """将 CSV 解析的行与已有学员按手机号匹配。"""
    phone_map = {s["phone"]: s for s in existing_students if s.get("phone")}

    for row in parsed_rows:
        matched = None
        phone = row.get("phone", "")
        if phone and phone in phone_map:
            matched = phone_map[phone]

        if matched:
            row["match_status"] = "matched"
            row["matched_student_id"] = matched["id"]
        else:
            row["match_status"] = "new"
            row["matched_student_id"] = None

    return parsed_rows
