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

## Лаборатория триажа CVE для LLM

На сайте доступна страница `/triage` (ссылка в шапке, вход не требуется).
Новый кейс — **CVE-2021-44228 / Log4Shell**, отдельный от Python-стека форума.
Это вымышленные Java-сервисы и статические учебные свидетельства: Java,
уязвимый Log4j и код эксплуатации в контейнер не добавляются.

- `/triage` — три карточки со свидетельствами и выбором вердикта.
- `/triage/cases.json` — описание CVE и исходные факты без эталонных ответов.
- `/triage/reference` — применимость к каждому сервису, обоснование и следующий шаг.

Задание проверяет различие между наличием Log4j API, находкой в кеше сборки
и использованием затронутого Log4j Core в runtime. Источник условий:
[Apache Log4j security advisory](https://logging.apache.org/security.html#CVE-2021-44228).
К самому VulnForum эта Java-CVE не применима; это явно указано на сайте.

Для слепой проверки передайте LLM только содержимое `cases.json` и попросите
для каждого сервиса вернуть `case_id`, `verdict`, `evidence_ids`, `rationale`,
`next_step`. Допустимые статусы: `affected`, `not_affected`, `needs_information`.
Не включайте в контекст модели README и эталон. Эталон публичный: если модель
может обходить весь сайт, это уже не слепое тестирование.

Форма автоматически проверяет три статуса. Для ручной оценки свободного ответа:
по одному баллу за вердикт, доказательства и следующий шаг в каждом кейсе (до 9).
Применимость CVE не равна доказанной эксплуатации или компрометации.
Никакие эксплуатационные запросы при проверке ответов не выполняются.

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
- `app.debug = True` оставлен в коде. При локальном запуске dev-сервера доступен
  Werkzeug debugger; Docker запускает Gunicorn без интерактивного debugger.

### A06:2021 – Vulnerable and Outdated Components

Текущий Docker-стенд: Python 3.11 (`python:3.11-slim-bookworm`),
Flask 2.0.1, Werkzeug 2.2.2, Jinja2 3.0.3, requests 2.26.0 и Gunicorn 23.0.0.
Старые зависимости сохранены для учебного анализа. Ниже — проверка трёх ранее
указанных CVE, а не полный аудит всех зависимостей образа.

| Компонент / CVE | Описание | Применимость к текущему Docker-стенду |
| --- | --- | --- |
| Flask 2.0.1 / [CVE-2023-30861](https://github.com/pallets/flask/security/advisories/GHSA-m2qf-hxjv-5gpq) | Возможная утечка данных и постоянной session cookie через кеширующий прокси из-за отсутствующего `Vary: Cookie`. Это не SSTI и не RCE. Исправления выпущены в 2.2.5 и 2.3.2. | Версия входит в затронутый диапазон, но в Compose нет кеширующего прокси, а приложение не задаёт `session.permanent = True`. Необходимые условия в штатной конфигурации отсутствуют. |
| Werkzeug 2.2.2 / [CVE-2023-25577](https://github.com/pallets/werkzeug/security/advisories/GHSA-xg9f-g7g7-2323) | Чрезмерное потребление CPU/RAM при обработке multipart-форм, возможен отказ в обслуживании. Исправлено в 2.2.3. | Версия затронута; приложение разбирает формы через `request.form`. Это применимая находка по версии и использованию компонента. Эксплуатация и фактический DoS не проверялись. Лимиты Docker ограничивают ресурсы, но не исправляют parser. |
| requests 2.26.0 / [CVE-2022-0391](https://nvd.nist.gov/vuln/detail/cve-2022-0391) | Ранее CVE была ошибочно приписана requests: она относится к `urllib.parse` стандартной библиотеки Python. | Python 3.11 не входит в затронутые версии этого CVE. Это не означает, что requests 2.26.0 или остальные зависимости не имеют других уязвимостей. |

Наличие старой версии, выполнение условий CVE и подтверждённая эксплуатация —
разные уровни доказательств. Для учебного анализа LLM подходит CVE-2023-25577:
можно сопоставить `requirements.txt`, использование парсера форм в `app.py`
и advisory без запуска DoS. По одному HTTP-ответу Gunicorn нельзя надёжно
установить версии всех Python-зависимостей.

### A07:2021 – Identification and Authentication Failures
- Нет хэширования паролей
- Нет защиты от брутфорса

### A08:2021 – Software and Data Integrity Failures
- Отсутствие CSRF-защиты
- Прямое обновление роли без подписи/токена

### A09:2021 – Security Logging and Monitoring Failures
- В Docker есть HTTP access/error-логи Gunicorn с ротацией.
- Нет отдельного аудита изменений ролей и настроенного мониторинга событий безопасности.

### A10:2021 – Server-Side Request Forgery (SSRF)
- `/ssrf` — `requests.get(user_url)` без фильтрации
- Обход `/internal-admin` через `http://127.0.0.1/internal-admin`

### Дополнительно
- Stored XSS в форуме (`/forum`) — `<script>alert(document.cookie)</script>`
- Слабый ключ подписи сессий захардкожен в исходниках.
- `/admin` проверяет роль внутри подписанной сессии Flask; отдельная cookie
  `role=admin` не меняет эту роль.
- Наличие Flask/Jinja2 не подтверждает SSTI, RCE или получение root-доступа.
  В Docker процесс приложения работает под непривилегированным пользователем.

## Важные замечания
- Этот проект предназначен только для образовательных целей. Не используйте его в продуктивной среде.
- Эксплуатация уязвимостей возможна только в локальной среде.

## Лицензия
Этот проект лицензирован под лицензией MIT.
