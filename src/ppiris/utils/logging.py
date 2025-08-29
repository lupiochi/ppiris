import os
import time
import sys
from ppiris.utils.common import ensure_dir

class Logger:
    def __init__(self, log_file):
        self.terminal = sys.__stdout__
        self.log = open(log_file, "a")

    def write(self, message):
        self.terminal.write(message)
        self.log.write(message)
        self.log.flush()

    def flush(self):
        self.terminal.flush()
        self.log.flush()

def setup_logging(save_dir: str):
    ensure_dir(save_dir)
    log_path = os.path.join(save_dir, "training.log")
    sys.stdout = Logger(log_path)
    sys.stderr = Logger(log_path)
    print("\n" + "=" * 80)
    print(f"TRAINING SESSION STARTED: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"MODEL SAVE DIRECTORY: {save_dir}")
    print("=" * 80 + "\n")