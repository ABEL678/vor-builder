import subprocess
result = subprocess.run(
    ['git', 'commit', '-m', 'feat: вкладка Валидация (2.4)'],
    encoding='utf-8',
    errors='replace'
)
print(f"Exit code: {result.returncode}")
