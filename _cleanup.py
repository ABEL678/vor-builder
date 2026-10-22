import subprocess
subprocess.run(['del', '_commit2.py'], shell=True)
result = subprocess.run(
    ['git', 'add', '.'],
    encoding='utf-8',
    errors='replace'
)
result = subprocess.run(
    ['git', 'commit', '-m', 'chore: удалить _commit2.py'],
    encoding='utf-8',
    errors='replace'
)
print(f"Exit code: {result.returncode}")
