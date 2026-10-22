import subprocess
subprocess.run(["git", "add", "_fix_commit.py"])
subprocess.run(["git", "commit", "--amend", "--no-edit"])
