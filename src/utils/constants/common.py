from pathlib import Path
BASE_PATH =  Path(__file__).resolve()
META_DIR = BASE_PATH.parents[3]/'meta'
SRC_DIR = BASE_PATH.parents[2]
UTILS_DIR = SRC_DIR/'utils'
CONFIG_DIR = UTILS_DIR/'config'
SRC_SRC = 1 << 0
SRC_DST = 1 << 1
SRC_BOTH = SRC_SRC | SRC_DST
MANUAL_START = 'MANUAL'
BOT_START = 'BOT'
MODE_CREATE = 1
MODE_UPDATE = 2