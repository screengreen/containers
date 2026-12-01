# Лабораторная работа 4. More Kubernetes

Разворачиваем сервис заметок на FastAPI (просто хранение заметок) с базой данных PostgreSQL 16 в Kubernetes.

## Что использовал

- Docker
- Minikube
- kubectl
- curl, openssl, Python 3

Команды выполняются из корня проекта. После запуска Minikube текущий контекст - `lab4`.

## Этапы развёртывания

### 1. Запуск Minikube

```bash
docker --version
minikube version
kubectl version --client
docker ps
```

![Проверка инструментов](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2013.56.53.png)

Дальше запустим миникуб
```bash
minikube start -p lab4 --driver=docker --cpus=2 --memory=4096
minikube status -p lab4
kubectl config current-context
kubectl get nodes
kubectl get pods -A
```

![Запуск Minikube](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2014.00.32.png)

Кластер запущен, нода `lab4` в статусе `Ready`.

### 2. Сборка образа приложения

Приложение находится в `app/`. Образ собирается на основе `python:3.12-slim`, зависимости устанавливаются из `requirements.txt`. Приложение запускается от пользователя `app`.

Сборка:
```bash
minikube -p lab4 image build -t notes-api:v1 ./app
minikube -p lab4 image ls | grep notes-api
```

![Сборка образа](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2014.21.30.png)

![Готовый образ](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2014.21.52.png)

Образ `notes-api:v1` доступен внутри Minikube. В Deployment используется `imagePullPolicy: Never`.

### 3. Применение манифестов

Манифесты находятся в `manifests/`:

- `configmap.yaml` — имя БД, адрес и порт PostgreSQL.
- `postgres-pvc.yaml` — постоянное хранилище на 1 GiB.
- `postgres-deployment.yaml` — PostgreSQL с подключённым PVC и readiness-пробой.
- `postgres-service.yaml` — ClusterIP на порте 5432.
- `app-deployment.yaml` — кастомный образ FastAPI, init-контейнер `init-db`, liveness и readiness-пробы.
- `app-service.yaml` — ClusterIP на порте 8000.

init-контейнер ожидает доступности PostgreSQL и создаёт таблицу `notes` через `CREATE TABLE IF NOT EXISTS`. После его завершения запускается FastAPI.

```bash
kubectl get storageclass
kubectl create namespace lab4

kubectl -n lab4 create secret generic postgres-secret --from-literal=POSTGRES_USER=notes --from-literal=POSTGRES_PASSWORD="$(openssl rand -hex 16)"

kubectl -n lab4 describe secret postgres-secret
kubectl -n lab4 apply --dry-run=server -f manifests/
kubectl -n lab4 apply -f manifests/
```

Secret создаётся при первом развёртывании, пароль в репозитории не хранится. При повторном развёртывании с существующим PVC не пересоздаём Secret с новым паролем.

![Применение манифестов](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2014.43.41.png)

### 4. Проверка ресурсов и логов

```bash
kubectl -n lab4 get pods -w
```

После запуска обоих Pod прекращаем наблюдение и смотрим ресурсы

```bash
kubectl -n lab4 rollout status deployment/postgres --timeout=180s
kubectl -n lab4 rollout status deployment/notes-api --timeout=180s
kubectl -n lab4 get all
kubectl -n lab4 get configmap,secret,pvc
```

![Состояние ресурсов](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2014.45.06.png)

Оба Deployment готовы, Pod находятся в состоянии `1/1 Running`, PVC - `Bound`.

```bash
kubectl -n lab4 logs deployment/notes-api -c init-db
kubectl -n lab4 logs deployment/notes-api -c notes-api
```

![Логи контейнеров](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2014.45.47.png)

init-контейнер дождался запуска БД и создал таблицу. Запросы к `/health` и `/ready` возвращают `200 OK`.

### 5. Проверка приложения

В отдельном терминале пробрасываем порт:

```bash
kubectl -n lab4 port-forward service/notes-api 8000:8000
```

Дальше кидаем курлы на тесты работоспособности сервиса и проверить, что все ок:
```bash
curl -i http://localhost:8000/health
curl -i http://localhost:8000/ready
curl http://localhost:8000/notes

curl -i -X POST http://localhost:8000/notes \
  -H "Content-Type: application/json" \
  -d '{"text":"Kuber lab 4 test"}'

curl -i -X POST http://localhost:8000/notes \
  -H "Content-Type: application/json" \
  -d '{"text":"test 2"}'

curl -s http://localhost:8000/notes | python3 -m json.tool
```

![Проверка API](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2014.52.15.png)

Оба POST-запроса вернули `201 Created`, GET-запрос вернул две созданные заметки.

### 6. Проверка volume

Проверяем записи в PostgreSQL и пересоздаём Pod базы данных:

```bash
kubectl -n lab4 exec deployment/postgres -- \
  psql -U notes -d notes -c "SELECT * FROM notes;"

kubectl -n lab4 get pods -l app=postgres
kubectl -n lab4 rollout restart deployment/postgres
kubectl -n lab4 rollout status deployment/postgres --timeout=180s
kubectl -n lab4 get pods -l app=postgres
kubectl -n lab4 get pvc
curl -s http://localhost:8000/notes | python3 -m json.tool
```

![Проверка volume](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2014.54.13.png)

Pod PostgreSQL изменился, PVC остался прежним, обе заметки сохранились.

### 7. Проверка Liveness и Readiness

Останавливаем PostgreSQL:

```bash
kubectl -n lab4 scale deployment/postgres --replicas=0
kubectl -n lab4 wait --for=delete pod -l app=postgres --timeout=120s
kubectl -n lab4 get pods
curl -i http://localhost:8000/health
curl -i http://localhost:8000/ready
kubectl -n lab4 get pods
```

![Остановка PostgreSQL](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2014.55.37.png)

`/health` возвращает `200`, `/ready` — `503`. FastAPI остаётся в статусе `Running`, но `READY` меняется на `0/1`, количество перезапусков — 0. Запросы выполняются через ранее открытый port-forward.

Восстанавливаем БД:

```bash
kubectl -n lab4 scale deployment/postgres --replicas=1
kubectl -n lab4 rollout status deployment/postgres --timeout=180s
kubectl -n lab4 get pods
curl -i http://localhost:8000/ready
curl -s http://localhost:8000/notes | python3 -m json.tool
```

![Восстановление PostgreSQL](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2014.57.15.png)

Оба Pod снова `1/1 Running`, `/ready` возвращает `200`, данные сохранены. FastAPI не перезапускался.
После восстановления БД повторяем запрос.

### 8. Повторный запуск init-контейнера

```bash
kubectl -n lab4 rollout restart deployment/notes-api
kubectl -n lab4 rollout status deployment/notes-api --timeout=180s
kubectl -n lab4 logs deployment/notes-api -c init-db
```

![Повторная инициализация](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2015.02.58.png)

Таблица уже существует, повторная инициализация завершилась успешно. Для дальнейших запросов к API необходимо заново запустить port-forward.

### 9. Проверка labels

```bash
kubectl -n lab4 get pods --show-labels
kubectl -n lab4 get deployments --show-labels
kubectl -n lab4 get pods -l app.kubernetes.io/part-of=notes
kubectl -n lab4 get pods -l app.kubernetes.io/component=backend
```

![Проверка labels](images/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA%20%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0%202026-12-01%20%D0%B2%2016.05.01.png)

По метке `part-of=notes` получаем оба Pod, по `component=backend` - только FastAPI. Оба Deployment готовы.
