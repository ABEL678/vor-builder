import subprocess
subprocess.run(["git", "add", "docs/context/TASKS.md"], check=True)
subprocess.run(["git", "commit", "-m", "docs: исправить статус этапа 1 в TASKS.md (60% -> 68%)"], check=True)
subprocess.run(["git", "push"], check=True)
result = subprocess.run(["git", "log", "--oneline", "-3"], capture_output=True, text=True, check=True)
print(result.stdout)
