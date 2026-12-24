from datetime import date, datetime, timedelta, time
import calendar
import pandas as pd
import uuid
from utils.constants.log_levels import SUCCESS, WARNING, EXCEPTION
from utils.constants.common import CONFIG_DIR, META_DIR, CONSTRAINT_PREFIXES
from utils.logger import audit_logger
from pathlib import Path
import contextvars
import logging
import json
import re
from utils.maps.inputsizing import SQL_TYPE_MAP

DDL_COL_RE = re.compile(
    r"^\s*"
    r"(?:\[(?P<name>[^\]]+)\]|(?P<name_plain>[A-Za-z_][A-Za-z0-9_]*))"
    r"\s+"
    r"(?:\[(?P<type>[^\]]+)\]|(?P<type_plain>[A-Za-z_][A-Za-z0-9_]*))"
    r"(?:\s*\(\s*(?P<params>[^)]+)\s*\))?",
    re.IGNORECASE,
)

#region session
session_container = contextvars.ContextVar('session_container', default=None)
SESSION_HISTORY = []

def prepare_unified_audit_trail() -> list[dict]:
    payload = {
        'flat' : [],
        'metrics' : [],
        'sessions': [],
        'logs': [],
    }
    for session in SESSION_HISTORY:
        session_id = session.get("session_id")
        parent_session_id = session.get("parent_session_id")
        command = session.get("command")
        
        for log in session.get("logs", []):

            payload['flat'].append({
                    "session_id": session_id,
                    "command": command,
                    "timestamp": log["timestamp"],
                    "level": log["level"],
                    "step_name": log["step_name"],
                    "parent_session_id": parent_session_id,
                    "record_type": "LOG",
                    "message": log["message"],
                    })
       
        for metric in session.get('metrics', []):
            enriched_metric = {
                "session_id": session_id,
                "command": command,
                "timestamp": metric["timestamp"],
                "level": metric["level"],
                "step_name": metric["step_name"],
                "parent_session_id": parent_session_id,
                "record_type": "METRIC", 
                "duration": metric["duration"],
                "batch_size": metric["batch_size"],
                "rows": metric["rows"],
                "message": f'batch size: {metric["batch_size"]}, duration: {metric["duration"]} , rows: {metric["rows"]}',
            }

            payload['flat'].append(enriched_metric)
            metric['session_id'] = session_id
            # payload['metrics'].append(metric)
    payload['flat'].sort(key=lambda x: x["timestamp"])

    tempo = {}
    for session in payload['flat']:
        key = session['session_id']
        if session['session_id'] not in tempo:
            status = session['level'] if session['level'] != 'INFO' else 'SUCCESS'
            entry = {
                'id': key,
                'pid': session['parent_session_id'],
                'p_start': session['timestamp'],
                'p_end': session['timestamp'],
                'command': session['command'],
                'status': status 
            }
            tempo[key] = entry
        else:
            tempo[key]['p_end'] = session['timestamp']
            tempo[key]['status'] = session['level'] if session['level'] != 'INFO' else 'SUCCESS'
    payload['sessions'] = [
        (
            item['id'],
            item['pid'],
            item['p_start'],
            item['p_end'],
            item['command'],
            item['status'],
        ) for item in tempo.values() 
    ]
    payload['logs'] = [(
        item['session_id'],
        item['command'],
        item['message'],
        item['level'],
        item['timestamp']
        ) for item in payload['flat'] if item.get('record_type') == 'LOG'
    ]
    
    payload['metrics'] = [(
        item['session_id'],
        item['command'],
        item['level'],
        item['duration'],
        item['batch_size'],
        item['rows'],
        item['timestamp']
        ) for item in payload['flat'] if item.get('record_type') == 'METRIC'
    ]
    return payload

def flush_all_sessions_to_storage():
    from utils.db_helper import flush_log_db
    db_failed = False
    prepared = prepare_unified_audit_trail()
    flat = prepared['flat']
    # print(f'prepared: {prepared}')
    try:
        flush_log_db(prepared)
    except Exception as db_error:
        db_msg_bucket = parse_odbc_error(db_error)
        db_failed = True
    try:
        for log in flat:
            audit_logger.log(
                level=getattr(logging, log["level"], logging.INFO),
                msg=log["message"],
                extra={
                    "session_id": log["session_id"],
                    "parent_session_id": log["parent_session_id"],
                    "task_name": log["command"],
                    "step_name": log["step_name"],
                    "level": log["level"],
                    "timestamp": log["timestamp"],
                }
            )
        if db_failed:
            print(f'bucket:{db_msg_bucket}')
            sessions = prepared.get("sessions") or []
            first_session_id = sessions[0][0] if sessions else None

            audit_logger.log(
                    level=getattr(logging, EXCEPTION, logging.INFO),
                    msg=f'database is unreachable: ',
                    extra={
                        "session_id": first_session_id,
                        "parent_session_id": None,
                        "task_name": 'ETL',
                        "step_name": 'FLUSH',
                        "level": EXCEPTION,
                        "timestamp": datetime.now()
                    }
                )
    except Exception as file_error:
        raise RuntimeError(f"CRITICAL: both db & fs failed. fs:{file_error}, db:{db_msg}") 
    finally:
        SESSION_HISTORY.clear()

def filter_logs(logs: list[dict], lg_level: str) -> list[dict]:
    """returns back filtered audit trail upon log level.
        Args:
            logs (list[dict]): audit trail.
            lg_level (str): audit level.
        Returns: 
            list[dict]: filtered audit trail

    """
    if lg_level == 'FULL':
        return logs    
    if lg_level == 'MEDIUM':
        allowed = {SUCCESS, WARNING, EXCEPTION}
        return [log for log in logs if log['level'] in allowed]
    
    if lg_level == 'SUCCESS':
        allowed = {SUCCESS, EXCEPTION}
        return [log for log in logs if log['level'] in allowed]
    return logs
def commit_session(lg_level: str) -> None:
    pass
    # print(f'hi from commit session:{lg_level}')
    # SESSION_HISTORY.append(session_container.get().copy())
    # print(f'filter logs calling ({lg_level})')
    # for msg in filter_logs(session_container.get(), lg_level):
    #     print(msg)
    # print('commit session')
def create_session(command: str = "DEFAULT", parent_session_id: str = None) -> dict:
    """creates a session based on the provided command.

    Args:
        parent_session_id (str): parent session. defaults to "None" (root session)
        command (str, optional): command identifier for the session. defaults to "DEFAULT".

    Returns:
        dict: Created session object.
    """
    if parent_session_id is None:
        active_parent = session_container.get()
        if active_parent:
            parent_session_id = active_parent.get("session_id")
    session = {
        "session_id": str(uuid.uuid4()),
        "parent_session_id": parent_session_id,
        "command": command,
        "status": "RUNNING",
        "start_time": datetime.now().isoformat(),
        "end_time": None,
        "metrics": [],
        "logs": []
    }
    SESSION_HISTORY.append(session)
    return session

def add_log(session: dict, step_name: str, message: str, level: str = "INFO") -> None:
    """add an audit trail entry.

        Args:
            session (dict): active session.
            step_name (str): process step name.
            message (str): message.
            level (str, optional): audit trail level. defaults to 'INFO'.
        Returns:
            None


    """
    # print(f'session from add log:{session}')
    session["logs"].append({
        "timestamp": datetime.now().isoformat(),
        "level": level,
        "step_name": step_name,
        "message": message
    })

def add_metric(session: dict, step_name: str, metric: dict, level: str = "FINEST") -> None:
    session['metrics'].append({
        "timestamp": datetime.now().isoformat(),
        "level": level,
        "step_name": step_name,
        "duration": metric["duration"],
        "batch_size": metric["batch_size"],
        "rows": metric["rows"]
    })

    

#endregion
#region tutti
def _strip_ident(ident: str) -> str:
    if ident.startswith("[") and ident.endswith("]"):
        return ident[1:-1]
    if ident.startswith('"') and ident.endswith('"'):
        return ident[1:-1]
    return ident


def _parse_column_line(line: str) -> dict | None:
    cleaned = line.strip().rstrip(",")
    if not cleaned or cleaned in ("(", ")"):
        return None

    match = DDL_COL_RE.match(cleaned)
    if not match:
        return None

    groups = match.groupdict()
    col_name = groups.get("name") or groups.get("name_plain")
    col_type_raw = groups.get("type") or groups.get("type_plain")
    if not col_name or not col_type_raw:
        return None

    col_type = col_type_raw.upper()
    params_raw = groups.get("params")
    params = [p.strip() for p in params_raw.split(",")] if params_raw else []
    size = prec = scale = None

    if col_type in ("DECIMAL", "NUMERIC", "INT") and params:
        prec = int(params[0])
        scale = int(params[1]) if len(params) > 1 else 0
    elif params:
        size = -1 if params[0].upper() == "MAX" else int(params[0])

    return {
        "type": col_type,
        "size": size,
        "prec": prec,
        "scale": scale,
    }
def parse_ddl_columns(ddl: str) -> list[dict]:
    start = ddl.find("(")
    end = ddl.rfind(")")
    
    if start == -1 or end == -1 or end <= start:
        return []
    body = ddl[start + 1 : end]
    columns: list[dict] = []

    skip_depth = 0 
    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        line = line.split("--", 1)[0].strip()
        if not line:
            continue

        lower = line.lower()

        if skip_depth > 0:
            skip_depth += line.count("(") - line.count(")")
            if skip_depth < 0:
                skip_depth = 0
            continue
        if lower.startswith(CONSTRAINT_PREFIXES):
            depth_delta = line.count("(") - line.count(")")
            if depth_delta > 0:
                skip_depth = depth_delta
            continue

        col = _parse_column_line(line)
        if col:
            columns.append(col)

    return columns


# def build_sizing(sql: str) -> list[dict]:
   
#     lines = sql.rstrip().splitlines()[3:-1]
#     source = []
#     for line in lines:
#         source.append(parse_ddl_column(line))
#     print(source)
#     return source
def build_input_sizes(payload: list[dict]) -> list[tuple]:
    sizes = []
    for col in payload:
        stype = col["type"]
        sql_type = SQL_TYPE_MAP[col["type"]]
        if stype in ("DECIMAL", "NUMERIC","INT"):
            sizes.append((sql_type, int(col["prec"]), int(col["scale"])))
        elif stype in ("VARCHAR", "NVARCHAR","CHAR"):
            sizes.append((sql_type, int(col["size"]), 0))
        else:
            sizes.append((sql_type, 0, 0))
    return sizes
def parse_odinass_list(value: str) -> list[int] | None:
    """Parse a comma-separated string of integers.

    Due to reference tables in odinass are looking like `_Reference113`,
    validate that every non-empty item can be converted to an integer.

    Args:
        value: Comma-separated string of numbers, e.g. ``"10, 20, 30"``.
            If ``None`` or not a string, parsing fails and returns ``None``.

    Return:
        A list of parsed integers if all items are valid integers, or ``None``
        if the input is invalid, empty, or contains non-integer values.
    """
    # just for (tests)
    if not isinstance(value, str):
        return None
    try:
        return [int(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError:
        return None
def rm(file_name: str):
    Path(file_name).unlink(missing_ok=True)
def parse_odbc_error(exc: BaseException) -> dict[str, str | None]:
    sqlstate = exc.args[0] if len(exc.args) > 0 else None
    raw_message = exc.args[1] if len(exc.args) > 1 else str(exc)
    driver_match = re.search(r"\[[^\]]+\]\[([^\]]+)\]", raw_message)
    ssl_match = re.search(r"\[error:([^\]]+)\]", raw_message)
    native_code_match = re.search(r"\((-?\d+)\)\s*\([^)]+\)\s*$", raw_message)
    odbc_func_match = re.search(r"\(([A-Za-z0-9_]+)\)\s*$", raw_message)
    ssl_detail = None
    if ssl_match:
        parts = ssl_match.group(1).split(":")
        ssl_detail = parts[-1].strip() if parts else ssl_match.group(1)

    return {
        "sqlstate": str(sqlstate) if sqlstate is not None else None,
        "driver": driver_match.group(1) if driver_match else None,
        "ssl_error": ssl_match.group(1) if ssl_match else None,
        "ssl_reason": ssl_detail,
        "native_code": native_code_match.group(1) if native_code_match else None,
        "odbc_function": odbc_func_match.group(1) if odbc_func_match else None,
        "raw_message": raw_message,
    }

def get_refs(area: str) -> list[str] | dict[str, str | None]:
    df = pd.read_excel(META_DIR/'vcb_v1.xlsx', 
        sheet_name='meta',
        header=None,
        usecols=area)
    if df.shape[1] == 1: 
        return df.iloc[:, 0].dropna().tolist()
    return { key : to_opt_str(val) for key, val in df.itertuples(index=False) }
def to_opt_str(val: object) -> str | None:
    if val is None or pd.isna(val):
        return None
    s = str(val).strip()
    return s if s else None
def parse_date_range(date_str: str, odinass: bool = True) -> tuple[datetime | date, datetime | date]:
    # to 2: add, fill & use json
    date_str = date_str.strip()
    parts = [p.strip() for p in date_str.split('-')]
    print(f'parts:{parts}')
    if '-' not in date_str:
        start = datetime.strptime(date_str, '%Y%m%d')
        end = start.replace(hour=23, minute=59, second=59)
    else:
        left, right = parts[0], parts[1]
        
        if not left and right:
            start = datetime(2001 if odinass else 1753, 1, 1, 0, 0, 0)
            end = datetime.strptime(right, '%Y%m%d').replace(hour=23, minute=59, second=59)
        elif left and not right:
            start = datetime.strptime(left, '%Y%m%d')
            end = datetime.now().replace(hour=23, minute=59, second=59)
        else:
            start = datetime.strptime(left, '%Y%m%d')
            end = datetime.strptime(right, '%Y%m%d').replace(hour=23, minute=59, second=59)
    if odinass:
        if left or '-' not in date_str:
            start = start.replace(year=start.year + 2000)
        end = end.replace(year=end.year + 2000)
    return start, end

def get_next_id(max_bytes: bytes) -> bytes:
    if not max_bytes:
        current_int = 0
    else:
        current_int = int.from_bytes(max_bytes, byteorder='big')

    next_int = current_int + 1
    return next_int.to_bytes(16, byteorder='big')

def _parse_yyyymmdd(value: str) -> date:
    return date(int(value[0:4]), int(value[4:6]), int(value[6:8]))
def get_rolling_window(
    window_name: str, 
    config_file: str | Path = CONFIG_DIR/'rolling_windows.json'
) -> tuple[datetime, datetime]:
    with config_file.open('r', encoding='utf-8') as f:
        config = json.load(f)
        window_data = next((w for w in config.get("windows", []) if w["name"] == window_name), None)
        months_back = window_data["months back"]
        days_ago = window_data["days ago"]
        is_odinass = (window_name == "odinass")
        # today = datetdatetime(2027,1,1,0,0,0)
        today = date.today()
        year = today.year
        month = today.month - months_back
        while month <= 0:
            month += 12
            year -= 1
        start_date = datetime(year, month, 1, 0, 0, 0)
        target_end_date = today - timedelta(days=days_ago)
        exclusive_end_date = target_end_date + timedelta(days=1)
        end_date = datetime.combine(exclusive_end_date, datetime.time.min)
        if is_odinass:
            start_date = start_date.replace(year=start_date.year + 2000)
            end_date = end_date.replace(year=end_date.year + 2000)
        print(f'{start_date}, {end_date}')
        return start_date, end_date

def get_rolling_window_standard(is_odinass: bool = True, delta: int = 1) -> tuple[datetime, datetime]:
    """returns back a tuple with 1st day at midnight of prev month & current day at the end of day for odinass
        and day before at midnight and current end of day for lsf
        Args:
            is_odinass (bool): represents odinass year offset flag.
            delta (int): represents days delta
        Returns:
            tuple[datetime, datetime]: a tuple containing start_date and end_date.
    """
    today = date.today()
    first_of_this_month = today.replace(day=1)
    first_of_prev_month_date = (
        first_of_this_month - timedelta(delta)
    ).replace(day=1)
    start_date = datetime.combine(
        first_of_prev_month_date, time.min
    )
    end_date = datetime.combine(
        today + timedelta(delta), time.min
    )

    if is_odinass:
        start_date = start_date.replace(year=start_date.year + 2000)
        end_date = end_date.replace(year=end_date.year + 2000)
    print(f'{start_date}, {end_date}')
    return start_date, end_date

def convert_hex_to_bytes(val: str) -> bytes:
    """converts hex from ms sql like 0x into bytes for SQLAlchemy
    """
    if pd.isna(val):
        return None
    val_str = str(val).strip()
    if val_str.startswith('0x') or val_str.startswith('0X'):
        val_str = val_str[2:]
    return bytes.fromhex(val_str)
def _shift_months_end(base_date: date, delta_months: int) -> date:
    month_index = (base_date.month - 1) + delta_months
    target_year = base_date.year + (month_index // 12)
    target_month = (month_index % 12) + 1
    last_day = calendar.monthrange(target_year, target_month)[1]
    return date(target_year, target_month, last_day)
def _compute_target_date(start_d: date, uom: str, delta: int) -> date:
    if uom == "day":
        return start_d + timedelta(days=delta)
    month_multipliers = {
        "month": 1,
        "quarter": 3,
        "year": 12,
    }
    if uom in month_multipliers:
        return _shift_months_end(start_d, delta * month_multipliers[uom] - 1)

def get_current_period(source: str) -> tuple[date, date] | None:
    periods_path = CONFIG_DIR/'periods.json'
    payload = json.loads(periods_path.read_text(encoding="utf-8"))
    data = payload[source]
    t_d = _parse_yyyymmdd(data['terminal_date'])
    d = _parse_yyyymmdd(data['current_date'])
    if d >= t_d:
        return None
    uom = data["uom"].strip().lower()
    delta = int(data["delta"])
    target_d = _compute_target_date(d, uom, delta)
    target_d = min(target_d, t_d)
    next_start_d = target_d + timedelta(days=1)
    data["current_date"] = next_start_d.strftime("%Y%m%d")
    periods_path.write_text(
       json.dumps(payload, ensure_ascii=False, indent=4) + "\n",
        encoding="utf-8",
    )
    return (d, target_d)

#endregion
