import subprocess
result = subprocess.run(
    ['git', 'add', '.'],
    encoding='utf-8',
    errors='replace'
)
result = subprocess.run(
    ['git', 'commit', '-m', 'chore: удалить временные скрипты'],
    encoding='utf-8',
    errors='replace'
)
print(f"Exit code: {result.returncode}")
