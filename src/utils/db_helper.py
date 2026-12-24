import pyodbc
from config import settings
from utils.common import session_container, add_log, add_metric, convert_hex_to_bytes, rm, parse_ddl_columns, build_input_sizes #, build_sizing
import pandas as pd
import re
import csv
import time
import uuid
from datetime import datetime, timedelta, date
import traceback
# from sqlalchemy import create_engine, Table, MetaData
from contextlib import contextmanager
from utils.constants.log_levels import EXCEPTION, SUCCESS, INFO, FINEST
from utils.constants.common import META_DIR, SRC_DIR, SYS_BOTH, SYS_SRC, SYS_DST, MODE_CREATE
from utils.infra import run_bcp_import, get_object_size_mb, run_bcp_bin
from pathlib import Path

ZSUBKONTO = 'ZSUBKONTO'
BATCH_SIZE = settings.BATCH_SIZE
TASK_1S_NAME = '1S FACT'
SHARE_PATH = settings.SHARE_PATH
#region db core
cp_struct = {
    "task_name": None,
    "last_period": None,
    "last_tref": None,
    "last_rref": None,
    "last_lineno": None,
    "total_rows": None,
    "status": None,
    "last_day" : None,
}
def add_tempdb_log(period: str, step: str, guid: str, cur: pyodbc.Cursor):
    cur.execute(get_sql_statements('insert_tempdb_log.sql', ';')[0], (guid, step, period))

def get_conn_strings(): 
    params = {
        'src_1cb' :{
            'DRIVER' : settings.SRC_1CB_DRV,
            'PORT' : settings.SRC_1CB_PORT,
            'SERVER' : settings.SRC_1CB_SRV,
            'DATABASE' : settings.SRC_1CB_DB,
            'UID' : settings.SRC_1CB_USR,
            'PWD' : settings.SRC_1CB_PWD,
            'TrustServerCertificate' : 'yes'
            },
        'src_lsf' :{
            'DRIVER' : settings.SRC_LSF_DRV,
            'PORT' : settings.SRC_LSF_PORT,
            'SERVER' : settings.SRC_LSF_SRV,
            'DATABASE' : settings.SRC_LSF_DB,
            'UID' : settings.SRC_LSF_USR,
            'PWD' : settings.SRC_LSF_PWD,
        },
        'dst' : {
            'DRIVER' : settings.DST_DRV,
            'PORT' : settings.DST_PORT,
            'SERVER' : settings.DST_SRV,
            'DATABASE' : settings.DST_DB,
            'UID' : settings.DST_USR,
            'PWD' : settings.DST_PWD,
            #  'TrustServerCertificate' : 'yes'
            }
    }    
    return {
        'src_1cb' : ";".join([f"{k}={v}" for k, v in params['src_1cb'].items()]),
        'src_lsf' : ";".join([f"{k}={v}" for k, v in params['src_lsf'].items()]),
        'dst' : ";".join([f"{k}={v}" for k, v in params['dst'].items()]),
    }

@contextmanager
def get_system_cursors(src: str = 'src_lsf', mode: int = SYS_BOTH):
    session = session_container.get()
    src_conn = None
    src_cursor = None
    dst_conn = None
    dst_cursor = None
    
    if session: add_log(session, f'get system cursors. mode {mode}', 'start', FINEST)
    need_src = bool(mode & SYS_SRC)       
    need_dst = bool(mode & SYS_BOTH)
    try:
        conn_strings = get_conn_strings()
        if need_dst:
            dst_conn = pyodbc.connect(conn_strings['dst'])
            dst_conn.autocommit = False 
            dst_cursor = dst_conn.cursor()
        if need_src:
            src_conn = pyodbc.connect(conn_strings[src], autocommit=True)
            src_cursor = src_conn.cursor()
        yield src_cursor, dst_cursor
        if dst_cursor:
            dst_conn.commit()
        if session:
            add_log(session, 'get system cursors', 'done', FINEST)
    # 2do - add raising repeatable & non-rep exceptions
    # except (pyodbc.ProgrammingError, pyodbc.DataError) as e:
    except Exception as e:
        if dst_conn: dst_conn.rollback()
        if session:
            add_log(session, 'get system cursors', f'{e}', EXCEPTION)
        raise
    finally:
        if src_conn: src_conn.close()
        if dst_conn: dst_conn.close()
def flush_log_db(logs: dict):
    with get_system_cursors('src_lsf', SYS_DST) as (_, dst_cur):
        statements = get_sql_statements('logs.sql')
        if logs['sessions']: dst_cur.executemany(statements[0], logs['sessions'])
        if logs['logs']: dst_cur.executemany(statements[1], logs['logs'])
        if logs['metrics']: dst_cur.executemany(statements[2], logs['metrics'])    
def get_sql_statements(file_name: str, splitter:str = '---' ) -> None:
    filepath = f"{SRC_DIR}/sql_queries/{file_name}"
    with open(filepath, 'r', encoding='utf-8') as f:
        sql_script = f.read()
    return [f'{cmd.strip()}' for cmd in sql_script.split(splitter) if cmd.strip()]

def get_data_chunks(cursor, batch_size=5000):
    while True:
        rows = cursor.fetchmany(batch_size)
        if not rows:
            break
        yield rows

def execute_sql_script(cursor, statement):
    commands = [cmd.strip() for cmd in statement.split(';') if cmd.strip()]
    for command in commands:
        cursor.execute(command)

def create_schema(name: str, view_name: str, aliases_only: bool) -> dict[str, str]:
    EXCLUDED = {
                'PREDEFINEDID',
                'OWNERIDRREF'
              
                }
    try:
        real_name = f'_Reference{name}'
        stage_stock_name = f'ZSREF{name}'
        # stage_buffer_name = f'ZBREF{name}'
        # tempo_name = f'ZTREF{name}'
        sql_select_statement = 'SELECT '
        sql_insert_statement = f'insert {stage_stock_name} ('
        # sql_create_buffer_statement = f'''
        #     DROP TABLE IF EXISTS {stage_buffer_name} ;
        #     create table {stage_buffer_name} (
        # '''
        sql_create_statement = f'''
            DROP TABLE IF EXISTS {stage_stock_name};
            create table {stage_stock_name} (
        '''
        # sql_create_tempo_statement = f'''
        #     create table {tempo_name} (
        # '''
        view_name = view_name.upper()
        sql_view_create_statement = f'drop view if exists {view_name};\n create view {view_name} as \n select \n\t'
        df = pd.read_excel(f'{META_DIR}/vcb_v1.xlsx', 
            sheet_name='fields',
            header=None)
        result = df[df[3] == real_name]
        
        if not result.empty:
            src_cnt = 0
            lines = []
            pk_s = ''
            pk_b = ''
            idx_p = []
            idx_b = []
            select_lines = []
            insert_lines = []
            view_select_lines = []
            view_join_lines = []
            spec_idx = set()
            was_composite_line = False
            for _, row in result.iterrows():
                
                data_type = str(row[10]).strip().lower() 
                
                col_name = row[4].upper()[1:]
                if col_name in EXCLUDED: continue 
                if 'TYPE' not in col_name: 
                    if data_type == 'binary' and row[11] == 1: fld = f'\n\tcast(cast({row[4]} as int) as char(1)) {col_name}'
                    elif data_type == 'timestamp': fld = f'convert(varchar(18), convert(binary(8), {row[4]}), 1) {col_name}'
                    else: fld = row[4]
                    select_lines.append(f'\n\t{fld}') 
                
                match = re.match(r"(FLD(\d+))", col_name)
                if match:
                    col_name_pure, field_n = match.groups()
                else:
                    col_name_pure = col_name
                    field_n = ''
                col_name_field_n = re.search(r"d+", col_name)
                if re.search(r"(RRREF|RTREF)$", col_name):
                    ref_type = 2
                    spec_idx.add(col_name_pure)
                elif re.search(r"RREF$", col_name) and not re.search(r"IDRREF|PARENT", col_name):
                    ref_type = 1
                    ref_ref = '10000000' if 'Перечисление' in str(row[7]) else row[8]
                elif col_name == 'IDRREF':
                    ref_type = 3
                    ref_ref = row[0]

                elif 'PARENT' in col_name:
                    ref_type = 4
                    ref_ref = row[0]
                else: 
                    ref_type = 0
                    ref_ref = ''
                p1 = int(float(row[11])) if pd.notna(row[11]) else None
                if p1 == -1: p1 = 'max'
                p2 = int(float(row[12])) if pd.notna(row[12]) else None
                p3 = int(float(row[13])) if pd.notna(row[13]) else None
                if data_type.startswith(('decimal', 'numeric')):
                    args_str = f"({p2}, {p3})"
                elif data_type.startswith('timestamp'):
                    data_type = 'char(18)'
                    args_str = ''
                else:
                    args_str = f"({p1})"
                args_isnull = f' not null' if row[14] == 0 else ''
                
                # skip TYPE (common, binary(1) field)
                if 'TYPE' in col_name: continue
                alias = row[15] if pd.notna(row[15]) else ''
                src_cnt += 1
                if ref_type == 1 :
                    lines.append(f"\t{col_name_pure}RTREF\tbinary(4) default 0x{ref_ref}{args_isnull}")
                    lines.append(f"\t{col_name_pure}RRREF\tbinary(16){args_isnull}")
                    insert_lines.append(f"\t{col_name_pure}RRREF")
                    if not aliases_only or pd.notna(row[15]):
                        # print(f'field_n: {field_n}, col name : {col_name_pure}')
                        view_select_lines.append(f'\tisnull(Z{field_n}.ID, 0) {alias if alias else "Z" + field_n + "ID"}')
                        view_join_lines.append(f'left join ZSUBKONTO Z{field_n} on Z{field_n}.Z_TYPE = ref.{col_name_pure}RTREF and Z{field_n}.Z_REF = ref.{col_name_pure}RRREF')
                    idx_p.append(f'''CREATE NONCLUSTERED INDEX UIX_{col_name_pure}_Type_Ref ON {stage_stock_name} ({col_name_pure}RTREF, {col_name_pure}RRREF);''')
                    # idx_b.append(f'''CREATE NONCLUSTERED INDEX UIX_{col_name_pure}_Type_Ref ON {stage_buffer_name} ({col_name_pure}RTREF, {col_name_pure}RRREF);''')
                if ref_type == 3 :
                    lines.append(f"\tIDTREF\tbinary(4) default 0x{ref_ref} not null")
                    lines.append(f"\tIDRREF\tbinary(16) not null")
                    insert_lines.append(f"\tIDRREF")
                    view_select_lines.append(f'zid.ID ZBGUID')
                    view_join_lines.append(f'inner join ZSUBKONTO zid on zid.Z_TYPE = ref.IDTREF and zid.Z_REF = ref.IDRREF')
                if ref_type == 4:
                    lines.append(f"\tPARENTIDRTREF\tbinary(4) default 0x{ref_ref} not null")
                    lines.append(f"\tPARENTIDRRREF\tbinary(16) not null")
                    insert_lines.append(f"\tPARENTIDRRREF")
                    view_select_lines.append(f'\tisnull(zpid.ID, 0) {alias if alias else "ZPID"}')
                    view_join_lines.append(f'left join ZSUBKONTO zpid on zpid.Z_TYPE = ref.PARENTIDRTREF and zpid.Z_REF = ref.PARENTIDRRREF')
                    idx_p.append(f'''CREATE NONCLUSTERED INDEX UIX_{col_name_pure}_Type_Ref ON {stage_stock_name} (PARENTIDRTREF, PARENTIDRRREF);''')
                    # idx_b.append(f'''CREATE NONCLUSTERED INDEX UIX_{col_name_pure}_Type_Ref ON {stage_buffer_name} (PARENTIDRTREF, PARENTIDRRREF);''')

                if ref_type in [0, 2]:
                    
                    match = re.search(r'_(.*)$', col_name)
                    cname = col_name_pure + (match.group(1) if match else "")
                    lines.append(f"\t{cname}\t{'char' if data_type == 'binary' and row[11] == 1 else data_type}  {args_str} {args_isnull}")
                    insert_lines.append(f"\t{cname}")
                    if not aliases_only or pd.notna(row[15]):
                        if 'char' in data_type: default_val = "''"
                        elif 'datetime' in data_type: default_val = "'1900-01-01'"
                        else: default_val = 0
                        col_alias = alias if alias else cname
                        if ref_type == 0:
                            view_select_lines.append(f"\tisnull({cname}, {default_val}) {col_alias}") 
                        elif not was_composite_line :
                            view_select_lines.append(f'\tisnull(Z{field_n}.ID, 0) {alias if alias else "Z" + field_n + "ID"}')
                            was_composite_line = True
                        else: was_composite_line = False
                        if ref_type == 2 and not was_composite_line:
                            view_join_lines.append(f'left join ZSUBKONTO Z{field_n} on Z{field_n}.Z_TYPE = ref.{col_name_pure}RTREF and Z{field_n}.Z_REF = ref.{col_name_pure}RRREF')
            for item in spec_idx:
                
                idx_p.append(f'''CREATE NONCLUSTERED INDEX UIX_{item}_Type_Ref 
                            ON {stage_stock_name} ({item}RTREF, {item}RRREF);''')
                # idx_b.append(f'''CREATE NONCLUSTERED INDEX UIX_{item}_Type_Ref 
                #             ON {stage_buffer_name} ({item}RTREF, {item}RRREF);''')
                
            pk_s = f'\n\tCONSTRAINT PK_{stage_stock_name} PRIMARY KEY CLUSTERED (IDTREF, IDRREF));\n'
            # pk_b = f'\n\tCONSTRAINT PK_{stage_buffer_name} PRIMARY KEY CLUSTERED (IDTREF, IDRREF));\n'
            # pk_t = f'\n\tCONSTRAINT PK_{tempo_name} PRIMARY KEY CLUSTERED (IDTREF, IDRREF));\n'
            sql_create_statement += ',\n'.join(lines) + '\n' + pk_s + '\n\n' + '\n'.join(idx_p)
            # sql_create_buffer_statement += ',\n'.join(lines) + '\n' + pk_b + '\n\n' + '\n'.join(idx_b)
            # sql_create_tempo_statement += ',\n'.join(lines) + '\n' + pk_t
            sql_select_statement += ','.join(select_lines) +f'\nfrom {real_name}'
            sql_view_create_statement += ',\n'.join(view_select_lines) + f'\nfrom {stage_stock_name} ref\n' + '\n'.join(view_join_lines)
            sql_insert_statement += ',\n'.join(insert_lines) + f") VALUES ({', '.join(['?'] * src_cnt)})"
    except Exception as e:
            print(f'schema exception: {e}')
            traceback.print_exc()
    return {
        'sql_create': sql_create_statement,
        # 'sql_buffer_create': sql_create_buffer_statement,
        # 'sql_create_tempo': sql_create_tempo_statement,
        'sql_select': sql_select_statement,
        'sql_view_create': sql_view_create_statement,
        'sql_insert': sql_insert_statement,
    }
#endregion
#region pagination
def get_or_create_checkpoint(dst_cursor, 
                             task_name, 
                             start_window, 
                             end_window,
                             last_day = None):
    if isinstance(start_window, str): start_window = datetime.fromisoformat(start_window)
    if isinstance(end_window, str): end_window = datetime.fromisoformat(end_window)
    cp = {}
    dst_cursor.execute(get_sql_statements('get_cp.sql')[0], 
                    (task_name))
    row = dst_cursor.fetchone()
    if row and row[0] == start_window and row[1] == end_window:
        return {
            "last_period": row[2],
            "last_tref": row[3],
            "last_rref": row[4],
            "last_lineno": row[5],
            "total_rows": row[6],
            "last_day": row[7],
            "is_resume": True
        }    
    init_tref = b'\x00' * 4
    init_rref = b'\x00' * 16
    dst_cursor.execute(get_sql_statements('upsert_log.sql')[0], (
        task_name, start_window, end_window, start_window, init_tref, init_rref, -1, last_day,
        task_name, start_window, end_window, start_window, init_tref, init_rref, -1
    ))
    cp = {
            "last_period": start_window,
            "last_tref": init_tref,
            "last_rref": init_rref,
            "last_lineno": -1,
            "total_rows": 0,
            "last_day" : None,
            "is_resume": False,
        }
    
    return cp

def update_checkpoint(dst_cursor : pyodbc.Cursor,  cp: dict) -> None:
    dst_cursor.execute(get_sql_statements('checkpoint_upd.sql')[0], 
                       (cp['last_period'], 
                        cp['last_tref'], 
                        cp['last_rref'], 
                        cp['last_lineno'], 
                        cp['total_rows'], 
                        cp['status'],
                        cp['last_day'],
                        cp['task_name']
                        ))
#endregion
#region staging
def create_schema():
    pass
    # create ZSUBKONTO, enums, ZENTITY (core)
    # create log tables
    # create registrators
    
    # create facts 
    # create docs
def upload_mgm_ref(ref_name: str):
    with get_system_cursors(mode=SYS_BOTH) as (_, dst_cursor):
        dst_cursor.execute(f'truncate table {ref_name};')
        dst_cursor.commit()
        run_bcp_import(
            csv_filepath=rf'{SHARE_PATH}\acc\{ref_name}.CSV',
            table_name=ref_name,
            delimiter=';',
            headers=True,
            crlf='\r\n')
    print(f'{ref_name} - done')
def backup_subkonto():
    session = session_container.get()
    add_log(session, 'backup subkonto', 'start')
    run_bcp_bin(
        file_path = f'{META_DIR}/subkonto.bin',
        sql_statement = f"SELECT [ID], [Z_TYPE], [Z_REF] FROM {ZSUBKONTO} ORDER BY [ID] ASC",
        batch_size = 50000,
        mode = "out")
    add_log(session, 'backup subkonto', 'finish')
def restore_subkonto():
    session = session_container.get()
    add_log(session, 'restore subkonto', 'prepare')
    with get_system_cursors(mode = SYS_BOTH) as (_, dst_cursor):
        dst_cursor.execute(f'truncate table {ZSUBKONTO}')
        dst_cursor.execute(f"ALTER INDEX UIX_Z_SUBKONTO_Type_Ref ON {ZSUBKONTO} DISABLE;")
        dst_cursor.commit()
        add_log(session, 'restore subkonto', 'start')
        print('start')
        run_bcp_bin(
            file_path = f'{META_DIR}/subkonto.bin',
            table_name = ZSUBKONTO,
            batch_size = 150000,
            mode = "in")
        add_log(session, 'restore subkonto', 'finish restore')
        dst_cursor.execute(f"ALTER INDEX UIX_Z_SUBKONTO_Type_Ref ON {ZSUBKONTO} REBUILD;")
        dst_cursor.execute(f"DBCC CHECKIDENT ('{ZSUBKONTO}', RESEED);")
        dst_cursor.execute(f"UPDATE STATISTICS {ZSUBKONTO};")
        add_log(session, 'restore subkonto', 'finish global')
#endregion
#region odinass
def upload_ref_os(ref_name: str) -> None:
    session = session_container.get()
    print(ref_name)
    statements = create_schema(ref_name, '', False)
    with get_system_cursors('src_1cb') as (src_cursor, dst_cursor):
        dst_cursor.execute(f'TRUNCATE TABLE ZSREF{ref_name}')
        src_cursor.execute(statements['sql_select'])
        dst_cursor.execute(f'select count(1) from {ZSUBKONTO}')
        row = dst_cursor.fetchone()
        add_log(session, 'upload ref', f'lines before:{row[0] if row else 0}')
        for chunk in get_data_chunks(src_cursor, 5000):
            dst_cursor.executemany(statements['sql_insert'], chunk)
        dst_cursor.execute(f'''
                    insert {ZSUBKONTO} (Z_TYPE, Z_REF)
                    select IDTREF, IDRREF from ZSREF{ref_name} s
                    where not exists (
                        select 1 from {ZSUBKONTO}
                        where s.IDTREF = Z_TYPE 
                            and s.IDRREF = Z_REF)
                ''')
        if dst_cursor.rowcount:
            print(f'new rows: {dst_cursor.rowcount}')
            add_log(session, 'update ref', f'ZSREF{ref_name} new rows: {dst_cursor.rowcount}')
            dst_cursor.execute(f'select count(1) from {ZSUBKONTO}')
            row = dst_cursor.fetchone()
            add_log(session, 'upload ref', f'lines after:{row[0] if row else 0}')
def create_view(dst_cursor: pyodbc.Cursor, statement: str) -> None:
        execute_sql_script(dst_cursor, statement)
def create_ref(name: str, view_name: str, aliases_only : bool) -> None:
        statements = create_schema(name, view_name, aliases_only)
        with get_system_cursors('src_1cb') as (src_cursor, dst_cursor):
            dst_cursor.execute(statements['sql_create'])
            create_view(dst_cursor, statements['sql_view_create'])
            upload_ref_os(name)
    
#deprecated
# def update_ref_standalone(ref_name: str, view_name: str, aliases_only: bool, session: dict) -> None:
#     try:
#         statements = create_schema(ref_name, view_name, aliases_only)
#         with get_system_cursors('src_1cb') as (src_cursor, dst_cursor):
#             update_ref(src_cursor, dst_cursor, ref_name, statements, session)
#     except Exception as e:
#         print(f'update ref standalone exception: {e}')
#         raise
# def create_view_standalone(ref_name: str, view_name: str, aliases_only: bool, session: dict) -> None:
#     try:
#         statements = create_schema(ref_name, view_name, aliases_only)
#         with get_system_cursors('src_1cb') as (src_cursor, dst_cursor):
#             create_view(dst_cursor, statements['sql_view_create'])
#     except Exception as e:
#         print(f'create view standalone exception: {e}')
#         raise
#deprecated
# def read_csv_chunks(file_path, chunk_size=200):
#     with open(file_path, mode='r', encoding='utf-8') as f:
#         reader = csv.DictReader(f, delimiter=';')
#         chunk = []
        
#         for row in reader:
#             processed_row = {
#                 'ZREF': convert_hex_to_bytes(row.get('ZREF')),
#                 'ZSYN': row.get('ZSYN'),
#                 'ZDESCR': row.get('ZDESCR')
#             }
#             chunk.append(processed_row)
#             if len(chunk) == chunk_size:
#                 yield chunk
#                 chunk = []
#         if chunk:
#             yield chunk

#     metadata = MetaData()
#     zenum_table = Table('ZENUM', metadata, autoload_with=engine)
#     try:
#         with engine.begin() as connection:
#             for chunk in read_csv_chunks('./enums.csv', chunk_size=200):
#                 connection.execute(zenum_table.insert(), chunk)
#     except Exception as e:
#         print(f"Exception: {e}")

# wo nolock (pagination)
def get_fact_table(period_from :str, period_to :str ) -> None:
    session = session_container.get()
    upd_cp = cp_struct.copy()
    with get_system_cursors('src_1cb') as (src_cursor, dst_cursor):
        src_cursor.fast_executemany = True
        dst_cursor.fast_executemany = True
        cp = get_or_create_checkpoint(dst_cursor, 
                                        'ZFACT1S', 
                                        period_from, 
                                        period_to)
        if not cp['is_resume']:
            dst_cursor.execute("truncate table ZFACT;") # fact table
            dst_cursor.execute("truncate table ZFACTSTG;") # batch table
        last_period = cp["last_period"]
        last_tref = cp["last_tref"]
        last_rref = cp["last_rref"]
        last_lineno = cp["last_lineno"]
        total_rows = cp["total_rows"]
        batch_num = 0
        start_time = time.time()
        create_t_accs(src_cursor)
        dst_cursor.execute('TRUNCATE TABLE ZFACTSTG')
        add_log(session, 'odinass fact', 'start')
        while True:
            batch_num += 1
            params = (
                BATCH_SIZE,
                BATCH_SIZE, last_period, period_to,                        
                BATCH_SIZE, last_period, last_tref,                         
                BATCH_SIZE, last_period, last_tref, last_rref,              
                BATCH_SIZE, last_period, last_tref, last_rref, last_lineno, 
                BATCH_SIZE, last_period, period_to,                         
                BATCH_SIZE, last_period, last_tref,                         
                BATCH_SIZE, last_period, last_tref, last_rref,              
                BATCH_SIZE, last_period, last_tref, last_rref, last_lineno
            )
            start_time = time.perf_counter()
            src_cursor.execute(get_sql_statements('get_ft_new.sql')[0], params)
            rows = src_cursor.fetchall()
            if not rows:
                upd_cp['task_name'] = 'ZFACT1S'
                upd_cp['last_period'] = last_period 
                upd_cp['last_tref'] = last_tref
                upd_cp['last_rref'] = last_rref 
                upd_cp['last_lineno']= last_lineno 
                upd_cp['total_rows'] = total_rows
                upd_cp['status'] ='SUCCESS'
                update_checkpoint(dst_cursor, upd_cp)
                break
                        
            dst_cursor.executemany(get_sql_statements('insert_fact_table.sql')[0], 
                                [row[:-3] for row in rows])
            add_metric(session, 
                        'batch',
                        {
                            "duration": round(time.perf_counter() - start_time, 2),
                            "batch_size" : round(get_object_size_mb(rows), 2),
                            "rows": len(rows)
                        })
            last_row = rows[-1]
            last_period = last_row[0]
            last_tref, last_rref, last_lineno = last_row[-3:]
            total_rows += len(rows)
            upd_cp['task_name'] = 'ZFACT1S'
            upd_cp['last_period'] =last_period
            upd_cp['last_tref'] = last_tref
            upd_cp['last_rref'] = last_rref 
            upd_cp['last_lineno'] = last_lineno
            upd_cp['total_rows'] = total_rows
            upd_cp['status'] = 'IN_PROGRESS'
            update_checkpoint(dst_cursor,  upd_cp)
        dst_cursor.execute('drop table if exists ZFACT')
        dst_cursor.execute(get_sql_statements('insert_fact_table_bw.sql')[0])

def get_docs() -> list:
    result = []
    with get_system_cursors('src_1cb') as (src_cursor, dst_cursor):
        dst_cursor.execute('select ZENTITY from ZENTITY where ZTYPE = 1')
        for (row,) in dst_cursor.fetchall():
            result.append(row)
    return result    
    
def create_t_accs(create_cursor: pyodbc.Cursor) -> None:
    create_cursor.execute(get_sql_statements('create_t_accs.sql',';')[0])
    create_cursor.execute(get_sql_statements('create_t_accs.sql', ';')[1])
                
def upload_docs(p_from: str, p_to: str) -> None:
    #
    # there is a need to create table & view manually
    # 2do - create table & view upon metadata
    #
    session = session_container.get()
    with get_system_cursors('src_1cb') as (src_cursor, dst_cursor):
        dst_cursor.fast_executemany = True
        create_t_accs(src_cursor)
        for doc in get_docs():
            stmnts = get_sql_statements(f'{doc}.sql')
            rows = src_cursor.execute(stmnts[0],(p_from, p_to))
            dst_cursor.execute(f'truncate table Z{doc.upper()}')
            for chunk in get_data_chunks(rows):
                dst_cursor.executemany(stmnts[1],chunk)
            add_log(session, 'upload docs', f'Z{doc.upper(): done}')
def populate_enums_rc():
    with get_system_cursors(mode = SYS_BOTH) as (_, dst_cur):
        statements = get_sql_statements('enums.sql')
        dst_cur.fast_executemany = True
        dst_cur.execute(statements[0])
        file_path = f'{META_DIR}/enums.csv'
        with open(file_path, mode='r', encoding='utf-8') as f:
            reader = csv.reader(f, delimiter='\t')
            rows = ((
                    convert_hex_to_bytes(row[0]),
                    convert_hex_to_bytes(row[1]),
                    row[2],
                    row[3],
                    0
                ) for row in reader)
            dst_cur.executemany(statements[1], rows)
            
# beware - recommended using csv fro meta
def init_subkonto():
   
    conn_strings = get_conn_strings()
    
    src_connection = None
    dst_connection = None
    try:
        src_connection = pyodbc.connect(conn_strings['src_1cb'])
        dst_connection = pyodbc.connect(conn_strings['dst'])
        dst_connection.autocommit = False 
        dst_cursor = dst_connection.cursor()
        dst_cursor.fast_executemany = True 
        
        src_cursor = src_connection.cursor()
        src_cursor.execute(get_sql_statements('get_refs.sql')[0])
        
        for row in src_cursor.fetchall():
            skonto_type = f'{int(row[0][10:]):08X}'
            try:
                statement = f"""
                    select 0x{skonto_type} ztype, 
                         _idrref zref
                    from [{row[0]}] (nolock)
                """
                source_cursor = src_connection.cursor()
                source_cursor.execute(statement)
                
                insert_query = "INSERT INTO Z_SUBKONTO(Z_TYPE, Z_REF) VALUES (?, ?)"
                
                for chunk in get_data_chunks(source_cursor, 5000):
                    dst_cursor.executemany(insert_query, chunk)

                dst_connection.commit()
                source_cursor.close()    
            except Exception as table_err:
                dst_connection.rollback()
                print(f'error processing {row[0]} (rolled back): {table_err}')
    except Exception as e:
        print(f'fatal: {e}')
    finally:
        if src_connection:
            src_connection.close()
        if dst_connection:
            dst_connection.close()

#endregion
#region lsf
def upload_lsf_ref(ref : str, mode: int) -> None:
    session = session_container.get()
    with get_system_cursors('src_lsf') as (src_cur, dst_cur):
        start_time = time.perf_counter()
        statements = get_sql_statements(f'pg_{ref}.sql')
        input_sizes = build_input_sizes(parse_ddl_columns(statements[0]))
        dst_cur.setinputsizes(input_sizes)
        dst_cur.fast_executemany = True
        if mode == MODE_CREATE:
            add_log(session,'manage lsf ref', f'create {ref}')
            dst_cur.execute(statements[0])
        src_cur.execute(statements[1])
        if mode != MODE_CREATE:
            add_log(session,'manage lsf ref', f'update {ref}')
            dst_cur.execute(statements[3])
        dst_cur.fast_executemany = True
        for chunk in get_data_chunks(src_cur, 50000):
            dst_cur.executemany(statements[2], chunk)
            add_metric(session, 'insert records',
                {
                    "duration": round(time.perf_counter() - start_time, 2),
                    "batch_size" : round(get_object_size_mb(chunk), 2),
                    "rows" : len(chunk)
                    })    
def upload_core(payload) -> int:
    guid = str(uuid.uuid4())
    session = session_container.get()
    last_key0 = 0
    last_key1 = 0
    batch_n = 0
    # dc = payload["dc"]
    total_rows = payload['total_rows']
    # path = f'./bcp/fact0{payload['idx']}{payload['df']}.csv'
    add_log(session, 'populate fact stg', 'start')
    # rm(path)
    # with open(path, mode="w", encoding="utf-8", newline="") as f:
    with get_system_cursors('src_lsf', SYS_BOTH) as (src_cur, dst_cur):
        dst_cur.fast_executemany = True
        while True:
            # if batch_n == 2: raise ConnectionError
            # batch_n += 1
            params = (
                payload['df'],
                payload['dt'],
                last_key0,
                last_key1,
                150000  
                )
            start_time = time.perf_counter()
            src_cur.execute(payload['stmnt'], params)
            has_rows = False
            batch_rows = 0
            last_row = None
            add_tempdb_log(None, 'before insert chunks', guid, dst_cur)
            print('next batch')
            start_time = time.perf_counter()
            for chunk in get_data_chunks(src_cur, 50000):
                has_rows = True
                batch_rows += len(chunk)
                last_row = chunk[-1]
                dst_cur.executemany(get_sql_statements('pg_populate_factstg.sql')[0], 
                    [row[:-2] for row in chunk])
                add_metric(session,
                        'insert batch',
                        {
                            "duration": round(time.perf_counter() - start_time, 2),
                            "batch_size" : round(get_object_size_mb(chunk), 2),
                            "rows" : len(chunk)
                        })
            add_tempdb_log(None, 'after insert chunks', guid, dst_cur)
            if not has_rows: break    
            total_rows += batch_rows
            last_key1, last_key0 = last_row[-2:]
    add_log(session, 'populate fact stg', 'finish')
    return total_rows

def upload_ft(period_from: str, period_to: str, idx : int):
    input_sizes = build_input_sizes(parse_ddl_columns(get_sql_statements('create_ft.sql')[1]))
    upd_cp = cp_struct.copy()
    session = session_container.get()
    add_log(session, 'upload', 'start')
    batch_n = 0
    # d_from = datetime.strptime(period_from, '%Y-%m-%d')
    # d_to = datetime.strptime(period_to, '%Y-%m-%d')
    d_from = date.fromisoformat(period_from)
    d_to = date.fromisoformat(period_to)
    # try: 
    with get_system_cursors('src_lsf', SYS_BOTH) as (_, dst_cur):
        # src_cur.fast_executemany = True
        print(f'enter upload:{idx}')
        cp = get_or_create_checkpoint(dst_cur, 
                                        f'ZFACTLSF{idx}', 
                                        d_from,   
                                        d_to) 
        
        current_date = cp['last_day'] + timedelta(days=1) if cp['last_day'] else d_from
        total_rows = cp['total_rows']
        count = 0
        
        while current_date <= d_to:
            day_from = current_date.strftime('%Y-%m-%d')
            next_date = current_date + timedelta(days=1)
            day_to = next_date.strftime('%Y-%m-%d')
            payload = {
                'dc' : dst_cur,
                'df' : day_from,
                'dt' : day_to,
                'stmnt' : get_sql_statements('pg_get_ledger.sql')[idx],
                'total_rows': total_rows,
                'idx' : idx
            }   
            
            total_rows = upload_core(payload)
            upd_cp['task_name'] = f'ZFACTLSF{idx}'
            upd_cp['last_period'] = 0
            upd_cp['last_tref'] = 0
            upd_cp['last_rref'] = 0
            upd_cp['last_lineno'] = count
            upd_cp['total_rows'] = total_rows
            upd_cp['last_day'] = current_date
            upd_cp['status'] = 'IN_PROGRESS'
            update_checkpoint(dst_cur,  upd_cp)
            dst_cur.commit()
            current_date = next_date
            count += 1
            print(f'{idx:}{current_date}')
        # final cut
        upd_cp['task_name'] = f'ZFACTLSF{idx}'
        upd_cp['last_period'] = 0
        upd_cp['last_tref'] = 0
        upd_cp['last_rref'] = 0
        upd_cp['last_lineno'] = count
        upd_cp['total_rows'] = total_rows
        upd_cp['last_day'] = None 
        upd_cp['status'] = 'SUCCESS'
        update_checkpoint(dst_cur,  upd_cp)
        print(f'done{idx}')
            
def group(period_from: str, period_to: str, history : bool = False) -> None :
    guid = str(uuid.uuid4())
    session = session_container.get()
    add_log(session, 'upload', 'start grouping')
    upd_cp =   upd_cp = cp_struct.copy()
    upd_cp['task_name'] = 'ZFACTLSF-GROUP'
    d_from = date.fromisoformat(period_from)
    d_to = date.fromisoformat(period_to)
    suffix = "1" if history else ""
    # !!! src equals dst !!!
    with get_system_cursors('dst', SYS_BOTH) as (src_cur, dst_cur):
        cp = get_or_create_checkpoint(dst_cur, 
                                        'ZFACTLSF-GROUP', 
                                        period_from,   
                                        period_to) 
        current_date = cp['last_day'] + timedelta(days=1) if cp['last_day'] else d_from
        total_rows = cp['total_rows']
        count = 0
        add_log(session,'upload', 'start create idx')
        add_tempdb_log(None, 'before create idx', guid, dst_cur)
        print('start group')
        # dst_cur.execute(get_sql_statements('lsf_idx.sql')[2])
        print('idx done')
        add_log(session,'upload', 'end create idx')
        add_tempdb_log(None, 'after create idx', guid, dst_cur)
        delete = get_sql_statements(f'pg_group{suffix}.sql')[2]
        select = get_sql_statements(f'pg_group{suffix}.sql')[0]
        insert = get_sql_statements(f'pg_group{suffix}.sql')[1]
        dst_cur.fast_executemany = True
        input_sizes = build_input_sizes(parse_ddl_columns(get_sql_statements('create_ft.sql')[1]))
        # print(input_sizes)
        # dst_cur.setinputsizes(input_sizes)
        while current_date <= d_to:
            next_date = current_date + timedelta(days=1)
            add_tempdb_log(current_date, 'group batch begin', guid, src_cur)
            # src_cur.execute(delete, (current_date,))
            # src_cur.commit()
            print('before select')
            src_cur.execute(select, (current_date,))
            print('inside group')
            while True:
                print('inside while')
                start_time = time.perf_counter()
                has_rows = False
                batch_rows = 0
                for chunk in get_data_chunks(src_cur, 150000):
                    has_rows = True
                    batch_rows += len(chunk)
                    dst_cur.executemany(insert, chunk)
                    print(len(chunk))
                    print(batch_rows)
                    add_metric(session, 
                                'group batch',
                                {
                                    "duration": round(time.perf_counter() - start_time, 2),
                                    "batch_size" : round(get_object_size_mb(chunk), 2),
                                    "rows": len(chunk)
                                })
                if not has_rows: break
                # add_tempdb_log(current_date, 'group batch end', guid, src_cur)
                total_rows += batch_rows
                upd_cp['total_rows'] = total_rows
                upd_cp['last_day'] = current_date
                upd_cp['status'] = 'IN_PROGRESS'
                update_checkpoint(dst_cur,  upd_cp)
                current_date = next_date
                dst_cur.commit()

        upd_cp['total_rows'] = total_rows
        upd_cp['last_day'] = None
        upd_cp['status'] = 'SUCCESS'
        update_checkpoint(dst_cur,  upd_cp)
        # add_tempdb_log(None, 'before create clust idx', guid, dst_cur)
        dst_cur.execute(get_sql_statements(f'lsf_idx{suffix}.sql')[0])
        # add_tempdb_log(None, 'after create clust idx', guid, dst_cur)
        add_log(session,'upload', 'end drop idx')
        add_log(session, 'upload', 'finish grouping')
def prepare_group(history: bool = False):
    session =    session = session_container.get()
    add_log(session, 'upload', 'prepare grouping')
    guid = str(uuid.uuid4())
    suffix = "1" if history else ""
    sql_stmnt = f'lsf_idx{suffix}.sql'
    print('prepare group')
    with get_system_cursors('src_lsf', SYS_BOTH) as (_, dst_cur):
        add_tempdb_log(None, 'before create clust idx', guid, dst_cur)
        # dst_cur.execute(get_sql_statements(sql_stmnt)[2])
        add_tempdb_log(None, 'after create clust idx', guid, dst_cur)
        dst_cur.execute(get_sql_statements(sql_stmnt)[1])
        add_tempdb_log(None, 'after create nonclust idx', guid, dst_cur)
        if not history:
            dst_cur.execute('truncate table ZLSF_FACT')
        print('prepare group done')
def prepare_upload():
    session =  session_container.get()
    add_log(session, 'upload', 'prepare')
    with get_system_cursors('src_lsf', 2) as (_, dst_cur):
        dst_cur.execute(get_sql_statements('prepare.sql')[0])
    print('done prepare upload')
#endregion

#region tst
def test(**kwargs):
    print(f'passed: {kwargs}')
#endregion
