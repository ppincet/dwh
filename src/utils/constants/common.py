from pathlib import Path
BASE_PATH =  Path(__file__).resolve()
META_DIR = BASE_PATH.parents[3]/'meta'
SRC_DIR = BASE_PATH.parents[2]
UTILS_DIR = SRC_DIR/'utils'
CONFIG_DIR = UTILS_DIR/'config'
SYS_SRC = 1 << 0
SYS_DST = 1 << 1
SYS_BOTH = SYS_SRC | SYS_DST
MANUAL_START = 'MANUAL'
BOT_START = 'BOT'
MODE_CREATE = 1
MODE_UPDATE = 2
CONSTRAINT_PREFIXES = (
    "primary key",
    "foreign key",
    "constraint",
    "unique",
    "check",
    "index",
    "key",
)