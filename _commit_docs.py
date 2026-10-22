import subprocess
result = subprocess.run(
    ['git', 'commit', '-m', 'docs: исправить статус этапа 2 (40%) и следующую сессию (2.5)'],
    encoding='utf-8',
    errors='replace'
)
print(f"Exit code: {result.returncode}")
