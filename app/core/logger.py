import logging
import sys
from logging.handlers import RotatingFileHandler
import os

# Ensure logs directory exists
log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "logs")
os.makedirs(log_dir, exist_ok=True)

# Standard log format
formatter = logging.Formatter(
    fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

# Set up the root logger
logger = logging.getLogger("darsenai")
logger.setLevel(logging.INFO)

# Console Handler
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(formatter)

# File Handler (rotating log up to 5MB, keep 3 backups)
file_handler = RotatingFileHandler(
    os.path.join(log_dir, "app.log"), maxBytes=5 * 1024 * 1024, backupCount=3
)
file_handler.setFormatter(formatter)

# Avoid adding handlers multiple times if instantiated multiple times
if not logger.handlers:
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

def get_logger(module_name: str) -> logging.Logger:
    """Returns a logger specifically named for the module requesting it"""
    return logger.getChild(module_name)
