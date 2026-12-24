# main entry point
import typer
import process
# import sys
# from utils.constants.common import MANUAL_START
from typing import Optional, Literal
from itertools import zip_longest


app = typer.Typer(
    help="CLI Engine ", add_completion=False
)

# def parse_odinass_list(value: str) -> list[int]:
#     '''
#         due to refernce table in odinass looks like _Reference113
#         we need to validate that each item is an int
#     '''
#     try:
#         return [int(item.strip()) for item in value.split(",") if item.strip()]
#     except ValueError:
#         raise typer.BadParameter('comma separated list of numbers is expected')

@app.command()
def manual(period: str = typer.Option(
        ...,
        help="period_from(optional)  - period_to (optional) . format YYYYMMDD"
        ),
        src: Literal["odinass", "lsf", "full"] = typer.Option(
            ...,
            "--src-type",
            help="src type. expected odinass, lsf, full"
        )):
        '''
        run manual period upload
        '''
        process.manual(period, src)


@app.command()
def daily(log_type: Optional[str] = typer.Option(
        "FULL",
        "--log-level",
        help="log level",
    ),
    ):
        '''
        run daily routines
        '''
        pass
        # process.check_etl_bot()
        # return
        # process.upload_docs()
        # process.get_fact_table('20260101-20261130')
        # process.update_refs()
        process.start_etl(log_type)
@app.command()
def history_upload(
    src: Literal['odinass', 'lsf'] = typer.Option(
        "lsf",
        "--src-type",
        help="Source system type"
    )
):
    '''
    upload history data upon utils/config/periods.json
    '''
    process.upload_history(src)

@app.command(context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
def custom(
    ctx: typer.Context,
    module: str = typer.Option(
        ...,
        '--module',
        help = 'Name of the module to execute from'
    ),
    method: str = typer.Option(
        ..., 
        "--method", 
        help="Name of the method to execute"
        ),
):
    '''
    run custom method with args
    '''
    args = {}
    for item in ctx.args:
        clean_item = item.lstrip("-")
        if "=" in clean_item:
            k, v = clean_item.split("=", 1)
            args[k] = v
    process.perform_command(module, method, args)
    
@app.command('manage-refs')
def manage_refs(
    src_type: Literal["odinass", "lsf"] = typer.Option(
        "odinass",
        "--src-type",
        help=(
           "Source system type (odinass or lsf). "
       ),
    ),
    ref_list: Optional[str] = typer.Option(
        ...,
        "--ref-list",
        help = ("Comma-separated list of refs"
                "Note: 'lsf' follows its own processing flow; see docs."),
    ),
    view_list: Optional[str] = typer.Option(
        None,
        "--view-list",
        help = "Comma-separated list of views names (e.g. NOVIEW, SPEC)",
    ),
    view_only: bool = typer.Option(
        False,
        '--view-only',
        help = 'create view only'
    ),
    aliases_only: bool = typer.Option(
        False,
        "--aliases-only",
        help="creates view if set",
    ),
    mode: str = typer.Option(
            "--both",
            "--ref-only",
            "--view-only",
            help="init mode (both, refs, view)"
        ),
    action: Literal["create", "update"] = typer.Option(
        ...,
        "--action",
    
        help="action - create or update"
    ),
):
    '''
        references management
    '''
   
    refs = []
    views = []
    if ref_list:
        refs = [item.strip() for item in ref_list.split(",") if item.strip()]
    if view_list:
        views = [item.strip() for item in view_list.split(",") if item.strip()]
    content = dict(zip_longest(refs, views, fillvalue=None))
    if src_type == 'lsf':
        process.lsf_manual_man(refs, action)
    if src_type == 'odinass':
        # parse_ref_list(ref_list)
        print('check numbers')
         
@app.command()
def init(
    log_type: str = typer.Option(
        "full",
        "--log-type",
        help = "Log type. Options: full, medium, successfull",
    ),
    
    # period: str = typer.Option(
    #     None,
    #     "--period",
    #     help="period_from(optional)  - period_to (optional)"),
):
    '''
        system init
    '''
    process.start_etl()
    # process.perform_global()
    # else:
    #     refs = []
    #     views = []
    #     if ref_list:
    #         refs = [item.strip() for item in ref_list.split(",") if item.strip()]
    #     if view_list:
    #         views = [item.strip() for item in view_list.split(",") if item.strip()]
    #     content = dict(zip_longest(refs, views, fillvalue=None))
    #     if src_type == 'lsf':
    #         process.create_lsf_ref(content)
    #     elif src_type == 'odinass':
    #         if view_only:
    #             process.create_refs(content, aliases_only, view_only)
    #         else:
    #             process.do_init(content, aliases_only)
    
if __name__ == "__main__": app()
    # try:
    #     app()
    # except Exception as e:
    #     print(e, file=sys.stderr)
    #     sys.exit(-1)
    

  
  
