"""Holt die Tischtennis-Daten auf dem PC und laedt sie zu GitHub hoch.

myTischtennis sperrt die GitHub-Server, von zu Hause aus klappt der Abruf.
Wird von der Windows-Aufgabenplanung alle 2 Stunden und bei der Anmeldung
gestartet (mit pythonw.exe, also ohne Fenster).
Protokoll: debug/pc_update.log
"""
import os
import subprocess
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(ROOT, "debug", "pc_update.log")
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
ENV = dict(os.environ, GCM_INTERACTIVE="never", GIT_TERMINAL_PROMPT="0", PYTHONIOENCODING="utf-8")


def run(*cmd):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=ENV, creationflags=NO_WINDOW, timeout=900)
    out = (p.stdout + p.stderr).strip()
    log("$ " + " ".join(cmd) + " -> " + str(p.returncode) + ("\n" + out[-3000:] if out else ""))
    return p.returncode


def log(msg):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    # Protokoll klein halten
    if os.path.exists(LOG) and os.path.getsize(LOG) > 500_000:
        os.replace(LOG, LOG + ".old")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("[%s] %s\n" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg))


def main():
    log("=== Start")
    run("git", "pull", "--rebase", "--autostash", "-q")
    python = sys.executable.replace("pythonw.exe", "python.exe")
    run(python, os.path.join("scraper", "scrape.py"), "tt")
    run("git", "add", "data/tt.json", "data/pages_tt.json")
    if run("git", "diff", "--cached", "--quiet") != 0:
        run("git", "commit", "-q", "-m", "Tischtennis-Daten vom PC")
        if run("git", "push", "-q") != 0:
            run("git", "pull", "--rebase", "-q")
            run("git", "push", "-q")
    log("=== Ende")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log("FEHLER: %r" % e)
