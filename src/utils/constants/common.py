from pathlib import Path
META_DIR = f'{Path(__file__).resolve().parents[3]}/meta'
SRC_DIR = Path(__file__).resolve().parents[2]
UTILS_DIR = f'{SRC_DIR}/utils'
CONFIG_DIR = f'{UTILS_DIR}/config'
SRC_SRC = 1 << 0
SRC_DST = 1 << 1
SRC_BOTH = SRC_SRC | SRC_DST