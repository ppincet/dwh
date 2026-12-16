import subprocess
import sys
from config import settings
import os
from email.message import EmailMessage
import smtplib

def send_email(content: dict):
    msg = EmailMessage()
    lines = [f"{key}: {value}" for key, value in content.items()]
    msg.set_content("\n".join(lines))

    smtp_host = settings.SMTP_SRVR
    smtp_port = settings.SMTP_PORT
    username = settings.SMTP_USR
    password = settings.SMTP_PWD

    with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
        print('before ehlo')
        server.ehlo()
        print('after ehlo')
        server.starttls()
        print('after strtttls')
        server.ehlo()
        print('after ehlo')
        server.login(username, password)
        server.send_message(msg)

def get_object_size_mb(obj):
    seen = set()
    
    def inner(o):
        o_id = id(o)
        if o_id in seen:
            return 0
        seen.add(o_id)
        
        size = sys.getsizeof(o)
        if isinstance(o, (list, tuple, set, frozenset)):
            size += sum(inner(item) for item in o)
        elif isinstance(o, dict):
            size += sum(inner(k) + inner(v) for k, v in o.items())
        return size
    return inner(obj) / (1024 * 1024)

def run_bcp_core(cmd: dict):
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,  
        stderr=subprocess.PIPE,  
        text=True,  
        encoding="cp866",  
    )
   
    if result.returncode == 0:
        return result.stdout
    else:
        error_msg = (
            f"bcp failed for file {csv_filepath}\n"
            f"STDERR: {result.stderr}\n"
            f"STDOUT: {result.stdout}"
        )
        raise RuntimeError(error_msg)
def run_bcp_bin(
    file_path: str,
    batch_size: int,
    mode: str,
    table_name:str | None = None,
    sql_statement: str | None = None
):
    if mode == "in":
        target = table_name
        direction = "in"
        extra_flags = ["-E", "-h", "TABLOCK"]
    else:
        target = sql_statement
        direction = "queryout"
        extra_flags = []

    
    cmd = [
        "bcp", 
        target,
        direction,
        file_path,
        "-S", settings.DST_SRV,  
        "-d", settings.DST_DB, 
        "-U", settings.DST_USR, 
        "-P", settings.DST_PWD,
        "-n",
        "-b", str(batch_size),
        "-a", "4096",
        "-e", "./logs/bcp_error_rows.err",
        *extra_flags
    ] 
    run_bcp_core(cmd)

def run_bcp_import(
    csv_filepath: str,
    table_name: str,
    delimiter: str = "\t",
    headers: bool = False,
    crlf: str = '\n'
):
    extra_args = ["-F", "2"] if headers else []
    cmd = [
        "bcp", table_name,
        "in", csv_filepath,
        "-c", 
        "-t", delimiter, 
        "-r", crlf, # !!!!! \r\n for win 
        "-h", "TABLOCK",  
        "-S", settings.DST_SRV,  
        "-d", settings.DST_DB, 
        "-U", settings.DST_USR, 
        "-P", settings.DST_PWD,
        "-k",
        "-e", "./logs/bcp_error_rows.err",
        "-m", "1",
        *extra_args
    ]
    run_bcp_core(cmd)

def get_fmt(
    fmt_filepath:str,
    table_name: str
):
    
    cmd = [
        "bcp", table_name,
        "format", "nul",
        "-c",
        "-t", delimiter,
        "-r", crlf,
        "-f", fmt_filepath,
        "-S", settings.DST_SRV,
        "-d", settings.DST_DB,
        "-U", settings.DST_USR,
        "-P", settings.DST_PWD,
    ]
    run_bcp_core(cmd)
    

