import sys
from pathlib import Path

from agentpass import data

# tau2 reads TAU2_DATA_DIR at import time, so point it at the downloaded data first.
data.use()
data.fetch()  # no-op once .cache/tau2-data exists; first run downloads it
sys.path.insert(0, str(Path(__file__).parent))

from loguru import logger  # noqa: E402

logger.remove()
