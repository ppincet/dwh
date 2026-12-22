import datetime
from utils import db_helper, common
from utils.constants.log_levels import FINEST, INFO, SUCCESS, WARNING, EXCEPTION, MODE_FULL, MODE_MEDIUM, MODE_SUCCESS
from utils.constants.common import MANUAL_START, BOT_START, MODE_CREATE, MODE_UPDATE
from config.settings import RETRY_DELAY, MAX_RETRIES
from utils.infra import send_email
from typing import List, Dict, Optional
import importlib
from utils.common import session_container, get_rolling_window,to_opt_str
from utils.decorators import process_task, retry_srv, persist_audit_trail
import json

ACTION_MAP: dict[str, int] = {
    "create": MODE_CREATE,
    "update": MODE_UPDATE,
}


# @persist_audit_trail
# @process_task('HISTORICAL DATA')
def upload_history(src: str):
    if src == 'lsf':
        for i in range(1,15):
            res = common.get_current_period(src)
            print(f'from process : res:{res}')
            if res == None:
                send_email(
                    {'Subject' : f'task for {src} is out of scope',
                    'From' : 'it.aibi@santaretail.by',
                    'To': 'vashkevich.pavel@santa.by'
                    }
                )
                break
@persist_audit_trail
@process_task('global')
def perform_global():
    try:
        session = session_container.get()
        common.add_log(session, 'global','start', INFO)
        db_helper.create_schema()
        # db_helper.restore_subkonto()
        
        content = common.get_refs('B:C') # odinass
        # create_refs(content, False, False)
        # # todo lsf region
        # common.add_log(session, 'global', 'finish', INFO)
        print(f'{common.get_rolling_window('lsf')}')
        print(f'{common.get_rolling_window('odinass')}')
        print(f'{common.get_rolling_window('qtd')}')
        # db_helper.restore_subkonto()
    except Exception as e:
        common.add_log(session, 'global', e, EXCEPTION)
        raise
@persist_audit_trail
@process_task('MANUAL FACT')
def manual(period:str, src: str):
    print(common.parse_date_range(period))
    print(src)
@persist_audit_trail
@process_task('update refs')
def update_refs():
    try:
        session = session_container.get()
        common.add_log(session, 'upd refs', 'start', INFO)
        for ref in common.get_refs('D'):
            db_helper.upload_mgm_ref(ref)
        # return
        # for ref in common.get_refs('B:C').keys():
        #    db_helper.upload_ref_os(ref)
        # common.add_log(session, 'upd refs', 'finish', INFO)
    except Exception as e:
        print(e)
        common.add_log(session, 'updrefs', e, EXCEPTION)
@process_task('create refs')
def create_refs(content: Dict[str, Optional[str]], aliases_only: bool, view_only: bool) -> None:
    session = session_container.get()
    try:
        common.add_log(session, 'refs/views creation', 'start common', INFO)
        for k, v in content.items():
            if k is None: continue
            if not view_only:
                print(f'{k}({v}) start')
                db_helper.create_ref(f'{k}', 
                    v if v is not None else f'VREF{k}',
                    aliases_only,
                    session)
                status = f'{k}({v}) done'
                common.add_log(session, 'create refs', status)
            else:
                db_helper.create_view_standalone(k, v, aliases_only, session)
            common.add_log(session, 'refs/views creation', status, SUCCESS)
    except Exception as e:
        common.add_log(session, 'refs/views creation', e, EXCEPTION)
        raise
@retry_srv(MAX_RETRIES, RETRY_DELAY)
@process_task('GET ODINASS FACT')
def get_fact_table(period: str, mode: str) -> None:
    period_range_os = (common.parse_date_range(period, True))
    db_helper.get_fact_table(*period_range_os)


@process_task('LSF FT PROC - GROUP')
def prepare_group():
    db_helper.prepare_group()

# @retry_srv(MAX_RETRIES, RETRY_DELAY)
@process_task('LSF FT PROC - GROUP')
def group_lsf(period_from, period_to):
    db_helper.group(period_from, period_to)

# @retry_srv(MAX_RETRIES, RETRY_DELAY)
@process_task('LSF FT PROC - PREPARE')
def prepare_upload():
    db_helper.prepare_upload()

@retry_srv(MAX_RETRIES, RETRY_DELAY)
@process_task('LSF FT PROC')
def upload_lsf_ft(period_from: str, period_to: str):
    prepare_upload()
    db_helper.upload_ft(period_from, period_to, 0)
    db_helper.upload_ft(period_from, period_to, 1)
    prepare_group()
    group_lsf(period_from, period_to)

@persist_audit_trail
@process_task('ETL PROC')
def start_etl(lg_lvl) -> None:
    session = session_container.get()
    try:
        common.add_log(session, 'start etl', 'enter etl')
        # db_helper.upload_mgm_ref('ZBFTREP01')
        # update_refs()
        # result = upload_docs()
        # result = get_fact_table()
        # upload_lsf_ft('2026-11-01', '2026-11-01')
        common.get_current_period()
        #result = check_updates()
        
        common.add_log(session, 'done etl', 'done etl', SUCCESS)
    except Exception as e:
        print(e)
        common.add_log(session, 'start etl', 'etl failed', EXCEPTION)
        raise
@process_task('ETL PROC')
def do_init(content: dict[str, str], aliases_only: bool) -> None:
    session = session_container.get()
    pass
    create_refs(content, aliases_only, False, session)

@persist_audit_trail
@process_task('custom')
def perform_command(module_name: str, command: str, args: dict[str, str]) -> None:
    method = getattr(importlib.import_module(module_name), command)
    if callable(method): method(**args)
@process_task()
def upload_docs() -> None:
    """upload all documents. use get_rolling_window_standard.

        Args:
            None.
        Returns:
            None.
    """
    session = session_container.get()
    # db_helper.upload_docs('40260101', '40261130')
    # db_helper.upload_docs(*common.get_rolling_window_standard(True))

@process_task('manage lsf refs')
def manage_lsf_refs(content: List[str], action: int, start: str = BOT_START) -> None:
    session = session_container.get()
    for item in content:
        if start == MANUAL_START: 
            print(item)
        else:
            common.add_log(session, 'manage lsf ref', f'{action} {item}')
        db_helper.upload_lsf_ref(item, action)
        if start == MANUAL_START: print(f'{item} - done')
        else:
            common.add_log(session,'manage lsf ref', f'{item} - done')

@persist_audit_trail
@process_task('manual start')
def lsf_manual_man(content: List[str], action: int):
    session = session_container.get()
    common.add_log(session, 'manual lsf ref mng', 'start')
    manage_lsf_refs(content, ACTION_MAP[action], MANUAL_START)
    common.add_log(session, 'manual lsf ref mng', 'finish')
    

