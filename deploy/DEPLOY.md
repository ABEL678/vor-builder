# Деплой vor-builder на Ubuntu VPS (рядом с СОД)

Плейсхолдеры: `vor-builder.example.com`, `/opt/vor-builder`, `vor-builder`.
Замените на реальные домен, путь и пользователя. Сервис живёт на том же VPS,
что и СОД; порт 8080 слушает только `127.0.0.1`, снаружи — nginx.

## 0. Требования

- Ubuntu 22.04/24.04, домен `vor-builder.example.com` с A-записью на IP сервера.
- Python 3.12+ (проект проверен на 3.14).
- Доступ `sudo`; nginx (уже есть от СОД); certbot.

## 1. Пользователь и каталог

```bash
sudo adduser --disabled-password --gecos "" vor-builder
sudo mkdir -p /opt/vor-builder
sudo chown vor-builder:vor-builder /opt/vor-builder
```

## 2. Код и виртуальное окружение

```bash
sudo -u vor-builder git clone https://github.com/ABEL678/vor-builder.git /opt/vor-builder
sudo -u vor-builder python3 -m venv /opt/vor-builder/.venv
sudo -u vor-builder /opt/vor-builder/.venv/bin/pip install --upgrade pip
sudo -u vor-builder /opt/vor-builder/.venv/bin/pip install -r /opt/vor-builder/requirements.lock
```

Каталоги данных (создаются при необходимости):

```bash
sudo -u vor-builder mkdir -p /opt/vor-builder/data/input /opt/vor-builder/data/output /opt/vor-builder/logs
```

## 3. Конфигурация `.env`

```bash
sudo -u vor-builder cp /opt/vor-builder/deploy/env.production.example /opt/vor-builder/.env
sudo -u vor-builder chmod 600 /opt/vor-builder/.env
sudo -u vor-builder nano /opt/vor-builder/.env
```

Заполните:
- `APP_HOST=127.0.0.1`, `APP_PORT=8080` (уже в шаблоне);
- `STORAGE_SECRET` и `VOR_BUILDER_API_TOKEN` — длинные случайные строки:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

- `VOR_BUILDER_API_TOKEN` тем же значением прописывается в СОД (`VOR_BUILDER_API_TOKEN`);
- `SHAREPOINT_*` — при работе с Витрокад (опционально: в UI синхронизация
  отключена флагом `SHAREPOINT_ENABLED = False`; СО приходят из СОД по API);
- `OLLAMA_*` — не обязательны: LLM компании СОД передаёт в запросе
  генерации (`llm_*`), ключ в `.env` Вор-билдера не хранится.

## 4. systemd

```bash
sudo cp /opt/vor-builder/deploy/vor-builder.service /etc/systemd/system/vor-builder.service
sudo systemctl daemon-reload
sudo systemctl enable --now vor-builder
sudo systemctl status vor-builder
sudo journalctl -u vor-builder -n 50 --no-pager
```

Проверка локального порта (токен не печатать в общий лог):

```bash
curl -s -H "Authorization: Bearer $VOR_BUILDER_API_TOKEN" http://127.0.0.1:8080/api/v1/health
# ожидается {"status":"ok"}
```

## 5. nginx: vhost и сертификат

1. Временный HTTP-конфиг для ACME: выпустите сертификат штатным certbot
   (тот же поток, что у СОД):

```bash
sudo certbot certonly --webroot -w /var/www/certbot \
  -d vor-builder.example.com --agree-tos -m admin@example.com --no-eff-email
```

2. Установите vhost (замените `vor-builder.example.com` и адрес SSO):

```bash
sudo cp /opt/vor-builder/deploy/nginx-vor-builder.conf /etc/nginx/sites-available/vor-builder
sudo ln -sf /etc/nginx/sites-available/vor-builder /etc/nginx/sites-enabled/vor-builder
sudo nginx -t
sudo systemctl reload nginx
```

## 5а. SSO/auth-proxy (только UI)

- В `deploy/nginx-vor-builder.conf` SSO-блок (`auth_request /_sso_auth`,
  `location @sso_login`) — заглушка-ориентир; выберите и установите
  механизм SSO (oauth2-proxy / auth-proxy) и пропишите эндпоинты.
- **SSO только для UI (`location /`).** `/api/v1/*` из auth-proxy исключён
  и закрыт токеном: иначе серверные вызовы СОД получат редирект на SSO.
- Локальный порт 8080 не должен быть доступен снаружи (UFW — только
  OpenSSH и Nginx Full, как у СОД).

## 5б. Запрет доступа к данным

Блок `location ~ ^/(data|logs|\.env|\.git) { return 404; }` в vhost;
наружу отдаются только UI и REST API.

## 6. Бэкап и восстановление SQLite

`data/vor.db` — отдельный источник правды Вор-билдера.

```bash
# Бэкап (перед обновлением и по расписанию, например cron ежедневно)
sudo -u vor-builder sqlite3 /opt/vor-builder/data/vor.db ".backup '/opt/vor-builder/data/vor.db.bak'"
sudo -u vor-builder cp /opt/vor-builder/data/vor.db.bak /opt/vor-builder/data/vor.db.bak.$(date +%F)
# Проверка целостности
sudo -u vor-builder sqlite3 /opt/vor-builder/data/vor.db.bak "PRAGMA integrity_check;"
```

Восстановление:

```bash
sudo systemctl stop vor-builder
sudo -u vor-builder cp /opt/vor-builder/data/vor.db.bak /opt/vor-builder/data/vor.db
sudo systemctl start vor-builder
```

## 7. Проверка и smoke

1. `curl -s -H "Authorization: Bearer <TOKEN>" https://vor-builder.example.com/api/v1/health` → `200 {"status":"ok"}`.
2. `curl -s -o /dev/null -w "%{http_code}" https://vor-builder.example.com/` → `302` на SSO (или `200` после входа через SSO).
3. `curl -s https://vor-builder.example.com/api/v1/health` без токена → `401` (не редирект SSO!).
4. Из СОД: ссылка «Вор-билдер» открывает интерфейс; действие «Сгенерировать ВОР» отрабатывает.
5. Прямой доступ к порту 8080 снаружи закрыт (UFW/только localhost).

## 8. Обновление и rollback

Обновление:

```bash
sudo -u vor-builder git -C /opt/vor-builder pull
sudo -u vor-builder /opt/vor-builder/.venv/bin/pip install -r /opt/vor-builder/requirements.lock
sudo -u vor-builder sqlite3 /opt/vor-builder/data/vor.db ".backup '/opt/vor-builder/data/vor.db.bak'"
sudo systemctl restart vor-builder
```

Rollback:

```bash
sudo systemctl stop vor-builder
sudo -u vor-builder git -C /opt/vor-builder checkout <предыдущая-ревизия>
sudo -u vor-builder /opt/vor-builder/.venv/bin/pip install -r /opt/vor-builder/requirements.lock
sudo -u vor-builder cp /opt/vor-builder/data/vor.db.bak /opt/vor-builder/data/vor.db
sudo systemctl start vor-builder
```

Проверка после rollback: health → `200`, навигация СОД → открывается.

## 9. Диагностика

```bash
sudo systemctl status vor-builder
sudo journalctl -u vor-builder -f
sudo nginx -t
sudo tail -n 50 /var/log/nginx/error.log
```

Токен API в логи не пишется; не печатайте его в командах, сохраняющих общую историю.
