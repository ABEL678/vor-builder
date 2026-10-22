import subprocess
import sys

result = subprocess.run(
    ["git", "add", "."],
    capture_output=True,
    text=True,
    encoding="cp1251",
    errors="replace",
)
print("git add:", result.stdout or result.stderr or "OK")

result = subprocess.run(
    ["git", "commit", "-m", "feat(ui): persistent state via app.storage.user (2.6)"],
    capture_output=True,
    text=True,
    encoding="cp1251",
    errors="replace",
)
print("git commit:", result.stdout or result.stderr or "OK")

result = subprocess.run(
    ["git", "push"],
    capture_output=True,
    text=True,
    encoding="cp1251",
    errors="replace",
)
print("git push:", result.stdout or result.stderr or "OK")

result = subprocess.run(
    ["git", "log", "--oneline", "-1"],
    capture_output=True,
    text=True,
    encoding="cp1251",
    errors="replace",
)
print("git log:", result.stdout)
