import subprocess
subprocess.run(["git", "add", "."], check=True)
subprocess.run(["git", "commit", "-m", "chore: cleanup temp files"], check=True)
