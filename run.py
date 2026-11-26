import os
import subprocess
import sys


def main():
    port = os.environ.get("PORT", "5000")
    workers = os.environ.get("GUNICORN_WORKERS", "2")
    threads = os.environ.get("GUNICORN_THREADS", "4")
    cmd = [
        "gunicorn",
        "app:app",
        "-b",
        f"0.0.0.0:{port}",
        "--workers",
        workers,
        "--threads",
        threads,
        "--timeout",
        "120",
    ]
    sys.exit(subprocess.call(cmd))


if __name__ == "__main__":
    main()
