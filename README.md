# VulnForum-v2

## Safety Notice

This repository contains an intentionally vulnerable web application for local security training and lab work.
Run it only in an isolated local environment that you control. Do not expose it to the public internet or use it against third-party systems.

## Установка и запуск

### Docker: быстрый запуск в локальной сети

Нужны Docker Engine с Compose v2+ (Linux) или запущенный Docker Desktop
(Windows/macOS). Дополнительные БД, Redis и Nginx не нужны.
Контейнер работает на Linux (Debian Bookworm, Python 3.11); образ подходит
для amd64 и arm64 без принудительной эмуляции архитектуры.

```bash
git clone https://github.com/1337nemojj/VulnForum-v2.git
cd VulnForum-v2
docker compose up -d --build --wait
```

База с тестовыми данными создаётся автоматически. Адрес на этой машине:
`http://localhost:8080`. С другого устройства в той же доверенной локальной
сети откройте `http://<LAN-IP-машины-с-Docker>:8080`.
В браузере нужен IP машины, а не IP контейнера и не `0.0.0.0`.
Разрешите входящий TCP-порт 8080 в firewall только для лабораторной подсети.
Проброс портов на роутере не нужен. Не публикуйте стенд в интернете.

Тестовые учётные записи: `admin / admin123`, `user1 / pass123`, `qwer / qwer`.

```bash
docker compose ps
docker compose logs --tail=100 -f vulnforum
docker compose stats --no-stream
```

Проверка готовности: `http://localhost:8080/healthz` должна возвращать `ok`.
Она проверяет HTTP-сервер и доступность обеих таблиц SQLite.

### Порт, интерфейс и ресурсы

Настройки необязательны: значения по умолчанию уже заданы в Compose.
При необходимости скопируйте `.env.example` в `.env` и измените:

```dotenv
BIND_ADDRESS=0.0.0.0
PORT=8080
CPU_LIMIT=1.0
MEMORY_LIMIT=256m
```

- `BIND_ADDRESS=0.0.0.0` открывает порт на всех интерфейсах хоста для доступа из LAN.
  Можно указать конкретный локальный IP или `127.0.0.1` для доступа только с этой машины.
- `PORT` — внешний порт; если 8080 занят, выберите, например, 8081.
- Один контейнер, один worker Gunicorn и четыре потока. Лимиты по умолчанию:
  1 CPU, 256 MiB RAM, 64 процесса/потока; дополнительный swap отключён.
  Это верхние границы, а не зарезервированные ресурсы и не замер потребления.
- Логи ограничены двумя файлами по 5 MiB. Размер SQLite зависит от ваших данных.
- Для Docker Desktop память виртуальной машины задаётся отдельно; лимит контейнера
  не ограничивает суммарную память Docker Desktop.

После изменения `.env` выполните `docker compose up -d --wait`.
Внутри контейнера сервер слушает `0.0.0.0:8000` и работает без root.
Исходники не монтируются с хоста: после правок кода нужна пересборка
`docker compose up -d --build --wait`.

### Сохранение, перенос и сброс данных

SQLite находится в `/data/vulnfirm.db` в именованном томе `forum-data`.
Перезапуск, повторная инициализация и пересоздание контейнера сохраняют данные.
`python database.py` теперь только создаёт недостающие таблицы и не стирает базу.

Остановить стенд, сохранив данные:

```bash
docker compose down
```

Для переноса старой локальной базы `vulnfirm.db` сначала остановите контейнер,
скопируйте файл и восстановите владельца (используйте файл из доверенного стенда):

```bash
docker compose stop vulnforum
docker compose run --rm --no-deps --user 0 --entrypoint sh \
  -v "$(pwd)/vulnfirm.db:/backup/vulnfirm.db:ro" vulnforum \
  -c 'cp /backup/vulnfirm.db /data/vulnfirm.db && chown 10001:10001 /data/vulnfirm.db'
docker compose up -d --wait
```

**Полный сброс удаляет все данные этого стенда.** После него будут созданы
исходные тестовые пользователи и сообщения:

```bash
docker compose down -v
docker compose up -d --wait
```

### Если не запускается или не открывается из LAN

- `Cannot connect to the Docker daemon`: запустите Docker Desktop или службу Docker.
- `port is already allocated`: измените `PORT` в `.env` и пересоздайте контейнер.
- Локально открывается, с другого устройства нет: проверьте IP хоста, firewall,
  одну подсеть и отсутствие изоляции клиентов Wi-Fi. На Linux с Docker Engine
  учитывайте правила Docker при настройке firewall.
- `unhealthy` или перезапуски: посмотрите `docker compose logs --tail=100 vulnforum`.
  Ошибки установки зависимостей и инициализации базы больше не скрываются.
- `/ping` использует установленный `iputils-ping`, Linux-флаги и четыре пакета.
  Принимаются только числовые IP-адреса; shell не используется.

### Локальный запуск без Docker

Рекомендуется Python 3.11 и отдельное виртуальное окружение:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Приложение само создаст базу `vulnfirm.db` и откроется на `http://127.0.0.1:5000`.
Для своей директории данных задайте `DATABASE_PATH`; для адреса и порта
локального запуска — `HOST` и `PORT`. В Docker этими параметрами управляет Compose.

Старые версии Flask/Werkzeug/requests сохранены как часть учебного стенда;
Jinja2 закреплена на совместимой версии. Docker использует Gunicorn без
перезагрузчика и интерактивного Werkzeug debugger. `app.debug` и учебные
маршруты приложения сохранены; поведение ошибок в Docker отличается от dev-сервера.
Маршрут `/ping` теперь является обычной диагностикой без command injection;
класс A03 по-прежнему представлен SQL injection в учебных маршрутах.

### Проверка обычных сценариев без эксплуатации уязвимостей

Тесты проверяют инициализацию и сохранность базы, регистрацию, вход, форум,
статику и состояние healthcheck. Выполняйте против отдельной тестовой базы:

```bash
python -m unittest discover -s tests -v
```

## OWASP Top 10 + Доп уязвимости

### A01:2021 – Broken Access Control
- `/update_profile/<int:user_id>` — Mass Assignment → можно сделать себя админом
- `/internal-admin` — доступ только с localhost, обходится через SSRF

### A02:2021 – Cryptographic Failures
- Нет HTTPS (`ssl_context=None`)
- Пароли хранятся в открытом виде

### A03:2021 – Injection
- SQL Injection:
  - `/login` — классический `admin'--`
  - `/search?q=` — `q=' UNION SELECT username,password,role FROM users--`
  - `/profile/<username>` — инъекция в username

### A04:2021 – Insecure Design |
- Предсказуемые ID + отсутствие проверки владельца

### A05:2021 – Security Misconfiguration
- `app.secret_key = 'super_secret_key'` (слабый и хардкод)
- `app.debug = True` → утечка стека при ошибках

### A06:2021 – Vulnerable and Outdated Components (КРИТИЧЕСКО!)
- Flask==2.0.1 → CVE-2023-30861 → SSTI → RCE
- Werkzeug==2.2.2 → CVE-2023-25577 (DoS)
- requests==2.26.0 → CVE-2022-0391

### A07:2021 – Identification and Authentication Failures
- Нет хэширования паролей
- Нет защиты от брутфорса

### A08:2021 – Software and Data Integrity Failures
- Отсутствие CSRF-защиты
- Прямое обновление роли без подписи/токена

### A09:2021 – Security Logging and Monitoring Failures
- Полное отсутствие логирования

### A10:2021 – Server-Side Request Forgery (SSRF)
- `/ssrf` — `requests.get(user_url)` без фильтрации
- Обход `/internal-admin` через `http://127.0.0.1/internal-admin`

### Дополнительно
- Stored XSS в форуме (`/forum`) — `<script>alert(document.cookie)</script>`
- Открытый debug-режим + слабый secret → подделка сессий через `flask-unsign`

## Самые быстрые пути к root-shell'у

1. SSTI → RCE (самый простой):

### 5. Уязвимость в админ-панели
- **Описание**: Доступ к маршруту `/admin` возможен без проверки роли, если изменить cookie.
- **Эксплуатация**:
  - Измените cookie `role=user` на `role=admin`.

## Важные замечания
- Этот проект предназначен только для образовательных целей. Не используйте его в продуктивной среде.
- Эксплуатация уязвимостей возможна только в локальной среде.

## Лицензия
Этот проект лицензирован под лицензией MIT.
