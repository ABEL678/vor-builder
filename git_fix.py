import subprocess
subprocess.run(["git", "add", "HANDOFF.md", "docs/context/TASKS.md"], check=True)
subprocess.run(["git", "commit", "-m", "docs: исправить расхождения (1.14 [x], прогресс 68%, текущая сессия 1.14)"], check=True)
subprocess.run(["git", "push"], check=True)
result = subprocess.run(["git", "log", "--oneline", "-3"], capture_output=True, text=True, check=True)
print(result.stdout)
