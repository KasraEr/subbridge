"""Command line: subbridge-cli <link-or-file> [--name N] [--spoken en] [--target fa]
Prepares the job (download / existing subtitles / speech recognition) and prints the manual translation parts."""
import argparse
import sys

from .pipeline import prepare
from .settings import Settings
from .translate.engine import Translator


def main():
    ap = argparse.ArgumentParser(prog="subbridge-cli")
    ap.add_argument("source")
    ap.add_argument("--name", default="")
    ap.add_argument("--spoken", default="")
    ap.add_argument("--target", default="")
    ap.add_argument("--translate", action="store_true", help="translate with the API configured in the app")
    a = ap.parse_args()
    s = Settings.load()
    if a.spoken:
        s.spoken_lang = a.spoken
    if a.target:
        s.target_lang = a.target
    log = lambda m: print(m, flush=True)
    last = [0.0]

    def progress(f, msg):
        if f < 0 or f - last[0] > 0.02 or f >= 1:
            last[0] = max(f, 0)
            print(f"  [{f * 100:5.1f}%] {msg}" if f >= 0 else f"  [ ... ] {msg}", flush=True)

    job = prepare(a.source, a.name, s, log, progress)
    print(f"\nJob: {job.path}\nSource subtitles: {job.source_srt}")
    if a.translate:
        Translator(job, s, log, progress).run_api()
        print(f"Translated: {job.target_srt}  (state: {job.state})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
