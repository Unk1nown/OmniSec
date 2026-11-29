from pathlib import Path
import subprocess
import sys


def run_chat() -> int:
    base_dir = Path(__file__).resolve().parent
    chat_script = base_dir.parent.parent / "extras" / "ia" / "pulseai" / "chat.py"

    if not chat_script.is_file():
        raise FileNotFoundError(f"No se encontró {chat_script}")

    result = subprocess.run(
        [sys.executable, str(chat_script)],
        cwd=str(chat_script.parent),
    )
    return result.returncode


if __name__ == "__main__":
    sys.exit(run_chat())
