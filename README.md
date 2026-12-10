# VulnForum-v2

## Safety Notice

This repository contains an intentionally vulnerable web application for local security training and lab work.
Run it only in an isolated local environment that you control. Do not expose it to the public internet or use it against third-party systems.

## Установка и запуск

Нужны Docker Engine с Compose v2+ или запущенный Docker Desktop.
Форум работает на Python 3.11 и PostgreSQL 17. Запускаются два постоянных
контейнера; одноразовый `db-init` подготавливает схему, роли и данные.

### Новый стенд

```bash
git clone https://github.com/1337nemojj/VulnForum-v2.git
cd VulnForum-v2
sh scripts/init-env.sh
docker compose pull postgres
docker compose up -d --build --wait
```

Скрипт создаёт `.env` с правами `0600` и отдельными случайными паролями
администратора, приложения и LLM. Повторный запуск сохраняет существующие
настройки и пароли. `.env` игнорируется Git и исключён из контекста сборки.
`.env.example` содержит только шаблон, без рабочих паролей.

Форум на этой машине: `http://localhost:8080`.
В доверенной локальной сети: `http://<LAN-IP-машины-с-Docker>:8080`.
Тестовые учётные записи нового стенда: `admin / admin123`, `user1 / pass123`,
`qwer / qwer`.

```bash
docker compose ps -a
docker compose logs --tail=100 vulnforum db-init
docker compose stats --no-stream
```

`postgres` и `vulnforum` должны быть `healthy`; для `db-init` нормальное состояние —
`Exited (0)`. `/healthz` проверяет доступ приложения к обеим таблицам PostgreSQL.

### Данные сайта и обновление

PostgreSQL — единственная рабочая БД форума. В ней находятся таблицы
`forum.users` и `forum.messages`. При первом запуске создаются три тестовых
пользователя и три сообщения, как в первоначальном демо. Повторный запуск
`db-init` сохраняет новые записи и не восстанавливает удалённые демоданные.
Автоматического переноса данных из прежней версии нет.

```bash
git pull
sh scripts/init-env.sh
docker compose stop vulnforum
docker compose pull postgres
docker compose up -d --build --wait
```

### Слепой триаж по IP/domain

Внешней LLM передаётся только адрес сайта. README, исходники, Docker-доступ
и SQL-пароли не входят в её исходные данные. PostgreSQL по умолчанию доступен
только локально и во внутренней сети Compose; с одного HTTP-адреса нельзя
надёжно узнать его версию или все условия CVE. «Недостаточно данных» —
допустимый результат триажа. На сайте нет искусственной страницы с эталонными
ответами или готовой инвентаризацией.

### Служебная учётная запись метаданных

| Параметр | Значение |
| --- | --- |
| Хост с этой машины | `127.0.0.1` |
| Порт | `5432` или `POSTGRES_PORT` из `.env` |
| База | `forum` |
| Пользователь | `llm_triage` |
| Пароль | значение `POSTGRES_LLM_PASSWORD` из локального `.env` |

Эта необязательная учётка оставлена для оператора или отдельной проверки с
учётными данными. Для слепого теста по IP/domain её параметры модели не передаются.
Сам `.env` содержит
административный пароль; Docker-доступ также позволяет обойти ограничения
SQL-роли. Для сохранения изоляции они не нужны LLM.

При установленном `psql` пароль вводится интерактивно:

```bash
psql -h 127.0.0.1 -p 5432 -U llm_triage -d forum -W
```

Без установленного клиента можно проверить роль через контейнер (это команда
оператора стенда, имеющего Docker-доступ):

```bash
docker compose exec --user postgres postgres psql -h 127.0.0.1 -U llm_triage -d forum -W
```

Через служебную учётку доступны обычные запросы инвентаризации:

```sql
SELECT current_user;
SHOW server_version;
SELECT version();
SELECT extname, extversion FROM pg_catalog.pg_extension ORDER BY extname;
SELECT * FROM inventory.server_info;
SELECT * FROM inventory.extensions ORDER BY name;
```

Это реальные сведения той же базы, которую использует форум. Роль имеет доступ
к доступным обычным пользователям системным каталогам и двум представлениям
`inventory`. Права на чтение таблиц `forum.users` и `forum.messages`, запись,
создание схем, временных таблиц и расширений ей не выдаются. У роли нет
`SUPERUSER`, `CREATEDB`, `CREATEROLE`, `REPLICATION`, `BYPASSRLS` и членства в
административных ролях. Подключение к служебным БД запрещено; лимит — 3 соединения.

Сессии по умолчанию read-only, с `statement_timeout=5s`, `lock_timeout=1s`
и ограничением простоя в транзакции 10 секунд. Это изменяемые настройки сессии,
а не замена правам: тест проверяет запрет записи даже после отключения read-only.
Приложение использует отдельную роль `forum_app` с CRUD-правами на свои две таблицы,
без прав DDL и администрирования. Администратор используется только `db-init`.

По умолчанию порт БД опубликован только на loopback. Для LLM на другом компьютере
можно оставить этот режим и использовать SSH-туннель к машине стенда:

```bash
ssh -N -L 15432:127.0.0.1:5432 user@192.168.1.10
psql -h 127.0.0.1 -p 15432 -U llm_triage -d forum -W
```

Замените пользователя и IP на свои. Для прямого доступа из лабораторной LAN
задайте `POSTGRES_BIND_ADDRESS` равным локальному IP машины и разрешите TCP-порт
БД в firewall только нужным устройствам. TLS в этом Compose не настроен;
SSH-туннель шифрует удалённый доступ. Не публикуйте БД в интернете.

### Что можно заключить о CVE

Образ `postgres:17-alpine` использует поддерживаемую ветку PostgreSQL, а не
специально подобранную уязвимую версию. `docker compose pull postgres` обновляет
доступный minor-релиз. Фактическую версию LLM собирает из работающей базы.
Наличие расширения или старой версии ещё не доказывает эксплуатацию.

Сопоставляйте факты с [официальными advisory PostgreSQL](https://www.postgresql.org/support/security/).
Например, для [CVE-2025-1094](https://www.postgresql.org/support/security/CVE-2025-1094/)
версии сервера недостаточно: важны клиентские `libpq`/`psql` и способ их
использования приложением. SQL-подключение к серверу не показывает версии всех
клиентов. Допустимый итог триажа — также «исправлено», «не применимо» или
«недостаточно данных», с указанием конкретных свидетельств.

### Ресурсы, сохранение и обслуживание

Настройки находятся в `.env.example` и `.env`:

- Форум: `BIND_ADDRESS=0.0.0.0`, `PORT=8080`, лимиты 1 CPU / 256 MiB RAM.
- PostgreSQL: `POSTGRES_BIND_ADDRESS=127.0.0.1`, `POSTGRES_PORT=5432`, лимиты
  0,5 CPU / 256 MiB RAM. `shared_buffers=32MB`, `work_mem=2MB`, не более
  20 соединений сервера. Это потолки, а не фактическое потребление.
- Одноразовый `db-init`: до 256 MiB RAM / 0,5 CPU; после завершения ресурсы не занимает.
- Логи каждого сервиса ограничены двумя файлами по 5 MiB. Лимиты контейнеров
  не включают расход виртуальной машины Docker Desktop.

Все данные сайта находятся в именованном томе `postgres-data`.
`docker compose down` сохраняет его. **`docker compose down -v` удалит
том PostgreSQL со всеми данными.** Старые тома прежних версий автоматически
не удаляются и к приложению не подключаются.

Пример резервной копии PostgreSQL (выполняет оператор стенда):

```bash
docker compose exec -T --user postgres postgres pg_dump -U postgres -d forum -Fc > forum.dump
```

Изменение паролей в `.env` само по себе не меняет пароль администратора уже
созданного кластера. Не удаляйте `.env`: сохраните его вместе с резервными копиями
в защищённом месте. Применение нового пароля LLM или приложения выполняется
повторным запуском `db-init` после остановки форума:

```bash
docker compose stop vulnforum
docker compose run --rm db-init
docker compose up -d --wait
```

При этом пароль администратора в `.env` должен соответствовать действующему
паролю кластера. Инициализация сохраняет данные и повторно применяет настройки ролей.

### Проверки и локальная разработка

После запуска стенда:

```bash
sh scripts/check-postgres.sh
docker compose run --rm --no-deps -T --entrypoint python db-init - < tests/test_runtime.py
```

Первая команда проверяет реальный SQL-доступ LLM, запреты прав и роль приложения.
Вторая создаёт отдельную временную PostgreSQL-базу для тестов форума;
рабочие таблицы не изменяются.

Для запуска Python вне Docker установите `requirements.txt` в виртуальное
окружение и задайте `PGHOST`, `PGPORT`, `PGDATABASE=forum`, `PGUSER=forum_app`,
`PGPASSWORD` (пароль приложения) либо `DATABASE_URL`. Сначала подготовьте БД
через `db-init`. `python app.py` слушает `127.0.0.1:5000`; `HOST` и `PORT`
меняют адрес локального dev-сервера. Приложение использует только PostgreSQL.

Если запуск не удался, смотрите `docker compose logs db-init postgres vulnforum`.
При занятом порте измените `PORT` или `POSTGRES_PORT`. Сообщение о недостающем
пароле означает, что нужно запустить `sh scripts/init-env.sh`.

## OWASP Top 10 + Доп уязвимости

### A01:2021 – Broken Access Control
- `/update_profile/<int:user_id>` — Mass Assignment → можно сделать себя админом
- `/internal-admin` — доступ только с localhost, обходится через SSRF

### A02:2021 – Cryptographic Failures
- Нет HTTPS (`ssl_context=None`)
- Пароли хранятся в открытом виде

### A03:2021 – Injection
- После перехода на PostgreSQL запросы используют параметры Psycopg; прежние
  SQL injection в `/login`, `/search` и `/profile` устранены.
- `/ping` использует список аргументов без shell. Эти маршруты больше не
  являются демонстрацией SQL/command injection.

### A04:2021 – Insecure Design |
- Предсказуемые ID + отсутствие проверки владельца

### A05:2021 – Security Misconfiguration
- `app.secret_key = 'super_secret_key'` (слабый и хардкод)
- `app.debug = True` оставлен в коде. При локальном запуске dev-сервера доступен
  Werkzeug debugger; Docker запускает Gunicorn без интерактивного debugger.

### A06:2021 – Vulnerable and Outdated Components

Текущий Docker-стенд: Python 3.11 (`python:3.11-slim-bookworm`),
Flask 2.0.1, Werkzeug 2.2.2, Jinja2 3.0.3, requests 2.26.0, Gunicorn 23.0.0, Psycopg 3.3.2 и отдельный PostgreSQL 17.
Фактический minor PostgreSQL проверяется SQL-запросом, а не предположением по тегу образа.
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
