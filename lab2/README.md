# ЛР 2. Docker Compose

**Задача:**
Compose-проект из трёх сервисов: JupyterHub, который хранит свои данные в PostgreSQL, и одноразовый init-контейнер, который готовит для него базу.

## Структура

```
├── docker-compose.yml     # основной артефакт
├── .env                   # переменные окружения
├── Dockerfile             # образ JupyterHub из ЛР №1
├── jupyterhub_config.py   # конфиг JupyterHub: подключение к PostgreSQL
└── init_db.py             # скрипт init-сервиса: создаёт базу для JupyterHub
```

## Сервисы


| Сервис       | Контейнер              | Образ                                              | Назначение                                                             | Порядок запуска        |
| ------------ | ---------------------- | -------------------------------------------------- | ---------------------------------------------------------------------- | ---------------------- |
| `db`         | `postgres-container`   | `postgres:14`                                      | База данных PostgreSQL                                                 | Первый                 |
| `init_db`    | `init-db-container`    | `python:3.11-slim`                                 | Одноразовый: создаёт базу `jupyterhub` и завершается (exit code 0)     | После db healthcheck   |
| `jupyterhub` | `jupyterhub-container` | `lab2-jupyterhub:1.0` (собирается из `Dockerfile`) | Приложение, доступно на [http://localhost:8000](http://localhost:8000) | После init_db (exit 0) |




## Описание docker-compose.yaml



### `init_db`

- `image: python:3.11-slim` — готовый образ Python.
- `env_file: .env` — переменные `DATABASE_URL` и `JUPYTERHUB_DB` берутся из `.env`.
- `volumes: ./init_db.py:/app/init_db.py:ro` — скрипт монтируется с хоста, только для чтения.
- `command` — устанавливает драйвер `psycopg` и запускает скрипт.
- `depends_on: db: condition: service_healthy` — ждёт готовности БД.
- `restart: "no"` — контейнер одноразовый, перезапускать его не нужно.



### `db`

- `image: postgres:14`.
- `env_file: .env` — `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`.
- `volumes: db_data:/var/lib/postgresql/data` — именованный том, данные сохраняются между перезапусками.
- `healthcheck` — команда каждые 5 секунд.
- `restart: unless-stopped` — перезапуск при падении.



### `jupyterhub`

- `build: context: . / dockerfile: Dockerfile` — образ автоматически собирается из `Dockerfile` рядом.
- `image: lab2-jupyterhub:1.0` — имя, которое присваивается собранному образу.
- `volumes`:
  - `./jupyterhub_config.py` — конфиг монтируется с хоста, только для чтения;
  - `jupyterhub_data:/data` — именованный том для служебных файлов hub'a
- `command` — запуск JupyterHub с нашим конфигом.
- `ports: "8000:8000"` — проброс порта наружу, как основного сервиса/приложения
- `depends_on: init_db: condition: service_completed_successfully` — ждёт успешного завершения init с exit 0.
- `healthcheck` — есть



## Запуск

```bash
docker compose up -d --build
```

Проверка, что JupyterHub хранит данные в PostgreSQL (должны появиться таблицы хаба):

```bash
docker compose exec db psql -U admin -d jupyterhub -c '\dt'
```



## Ответы на вопросы:

1. Можно ли ограничивать ресурсы (например, память или CPU) для сервисов в docker-compose.yml? Если нет, то почему, если да, то как?

**Ответ:**
Да. Для этого есть раздел `deploy.resources`:

```yaml
services:
  jupyterhub:
    deploy:
      resources:
        limits:
          cpus: "1.0"      
          memory: 512M     
        reservations:
          cpus: "0.25"
          memory: 256M
```

- `limits` (жёсткий предел) — максимум, который контейнер может использовать. При превышении лимита памяти контейнер будет остановлен по OOM.
- `reservations` (гарантированный минимум) — ресурсы, которые резервируются за контейнером.

---

2. Как можно запустить только определенный сервис из docker-compose.yml, не запуская остальные?

**Ответ:**
Указать имя сервиса в команде:

```bash
docker compose up -d db
```

При этом Compose запустит и сервисы, от которых он зависит через `depends_on`. Чтобы запустить строго один сервис без зависимостей, можно воспользоваться флагом `--no-deps`:

```bash
docker compose up -d --no-deps jupyterhub
```