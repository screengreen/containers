# Лабораторная работа №3. Kubernetes

## Цель работы

Развернуть локальный кластер Kubernetes с помощью Minikube и запустить в нём веб-сервис Nextcloud, работающий с базой данных PostgreSQL. Затем доработать манифесты: вынести пароли и другие важные данные в Secret, конфигурацию — в ConfigMap, добавить Liveness и Readiness пробы.

## Окружение

- macOS, Docker Desktop
- Minikube (драйвер `docker`)
- kubectl

## Структура репозитория

| Файл | Объект | Назначение |
|---|---|---|
| `pg_configmap.yml` | ConfigMap `postgres-configmap` | Имя базы данных (`POSTGRES_DB`) |
| `pg_secret.yml` | Secret `postgres-secret` | Логин и пароль PostgreSQL |
| `pg_service.yml` | Service `postgres-service` | Доступ к PostgreSQL по имени внутри кластера (порт 5432) |
| `pg_deployment.yml` | Deployment `postgres` | Под с PostgreSQL 14 |
| `nextcloud_configmap.yml` | ConfigMap `nextcloud-configmap` | Несекретные переменные Nextcloud |
| `nextcloud.yml` | Secret `nextcloud-secret` + Deployment `nextcloud` | Пароль администратора и под Nextcloud с пробами |
| `screenshots/` | — | Скриншоты хода работы |

---

## Часть 1. Установка и запуск Minikube

Docker Desktop, Minikube и kubectl установлены через Homebrew:

```bash
brew install --cask docker
brew install kubectl minikube
```

Запуск кластера и проверка:

```bash
minikube start --driver=docker
docker ps
kubectl config view
kubectl get nodes
```

В списке контейнеров Docker присутствует контейнер `minikube`, `kubectl config view` показывает конфигурацию созданного кластера, нода `minikube` находится в состоянии `Ready`.

![Проверка кластера Minikube](screenshots/minikube_cluster_check.png)

---

## Часть 2. Развёртывание PostgreSQL и Nextcloud

### PostgreSQL

Созданы манифесты ConfigMap, Service и Deployment для PostgreSQL. Объекты созданы командами:

```bash
kubectl create -f pg_configmap.yml
kubectl create -f pg_service.yml
kubectl create -f pg_deployment.yml
```

Проверка созданных ресурсов:

```bash
kubectl get configmaps
kubectl get services
kubectl get deployments
kubectl get pods
```

Под PostgreSQL в состоянии `Running`, Service `postgres-service` типа NodePort открыт на порту 5432.

![Ресурсы PostgreSQL](screenshots/postgres_resources.png)

Через `kubectl describe` видно, что у созданных объектов больше атрибутов, чем в исходных манифестах: манифест — это лишь шаблон, недостающие поля (стратегия обновления, политики, значения по умолчанию) Kubernetes заполняет сам.

### Nextcloud

Создан манифест `nextcloud.yml`, содержащий два объекта, разделённых `---`: Secret с паролем администратора и Deployment с Nextcloud. Nextcloud подключается к базе по имени сервиса `postgres-service`.

```bash
kubectl create -f nextcloud.yml
kubectl get pods
kubectl get deployments
kubectl get secrets
```

Сначала под находится в состоянии `ContainerCreating` (загрузка образа), затем переходит в `Running`. Содержимое Secret при просмотре не отображается.

![Запуск пода Nextcloud](screenshots/nextcloud_pod_started.png)

После запуска Nextcloud автоматически выполняет установку. Ход установки отслеживается командой:

```bash
kubectl logs -f deploy/nextcloud
```

Установка завершается сообщением `Nextcloud was successfully installed`, после чего стартует веб-сервер Apache.

### Доступ к Nextcloud извне

Для доступа к интерфейсу создан Service типа NodePort, а трафик пробрасывается встроенным туннелем Minikube:

```bash
kubectl expose deployment nextcloud --type=NodePort --port=80
minikube service nextcloud
```

При использовании драйвера Docker на macOS Minikube поднимает туннель на `127.0.0.1` со случайным портом; терминал с туннелем должен оставаться открытым.

![Туннель minikube service](screenshots/minikube_service_tunnel.png)

Вход выполнен с учётной записью администратора из переменных `NEXTCLOUD_ADMIN_USER` и `NEXTCLOUD_ADMIN_PASSWORD`:

![Главная страница Nextcloud после входа](screenshots/nextcloud_dashboard.png)

---

## Часть 3. Самостоятельное задание

### Логин и пароль PostgreSQL перенесены в Secret

Создан манифест `pg_secret.yml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: postgres-secret
type: Opaque
stringData:
  POSTGRES_USER: "..."
  POSTGRES_PASSWORD: "..."
```

В `pg_configmap.yml` осталась только переменная `POSTGRES_DB`. Deployment PostgreSQL получает переменные из обоих источников:

```yaml
envFrom:
  - configMapRef:
      name: postgres-configmap
  - secretRef:
      name: postgres-secret
```

В Deployment Nextcloud переменные `POSTGRES_USER` и `POSTGRES_PASSWORD` теперь берутся из Secret через `secretKeyRef`.

`kubectl describe secret` показывает только размер значений в байтах, но не сами значения, в отличие от ConfigMap:

![ConfigMap и Secret PostgreSQL](screenshots/postgres_secret_configmap.png)

### Переменные Nextcloud перенесены в ConfigMap

Создан манифест `nextcloud_configmap.yml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: nextcloud-configmap
data:
  NEXTCLOUD_UPDATE: "1"
  ALLOW_EMPTY_PASSWORD: "yes"
  POSTGRES_HOST: "postgres-service"
  NEXTCLOUD_TRUSTED_DOMAINS: "127.0.0.1"
  NEXTCLOUD_ADMIN_USER: "..."
```

Из блока `env` Deployment Nextcloud эти переменные удалены, ConfigMap подключён целиком:

```yaml
envFrom:
- configMapRef:
    name: nextcloud-configmap
```

В `env` остались только ссылки на значения из других объектов: `POSTGRES_DB` (из `postgres-configmap`), `POSTGRES_USER`, `POSTGRES_PASSWORD` (из `postgres-secret`) и `NEXTCLOUD_ADMIN_PASSWORD` (из `nextcloud-secret`).

![Применение ConfigMap Nextcloud](screenshots/nextcloud_configmap_apply.png)

Изменённый Deployment применялся командой `kubectl replace`, а не `kubectl apply`: объект изначально создавался через `kubectl create`, и `apply` объединял новое описание переменной со старым, из-за чего у `POSTGRES_DB` оказывалось два источника значения одновременно.

Также установлено, что изменения в ConfigMap и Secret не попадают в уже запущенные поды — переменные окружения читаются только при старте контейнера, поэтому после изменения конфигурации под нужно перезапустить (`kubectl rollout restart deployment/nextcloud`).

### Liveness и Readiness пробы

В контейнер Nextcloud добавлены две пробы, обращающиеся к служебной странице `/status.php`:

```yaml
readinessProbe:
  httpGet:
    path: /status.php
    port: 80
    httpHeaders:
    - name: Host
      value: "127.0.0.1"
  initialDelaySeconds: 30
  periodSeconds: 10
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /status.php
    port: 80
    httpHeaders:
    - name: Host
      value: "127.0.0.1"
  initialDelaySeconds: 300
  periodSeconds: 20
  failureThreshold: 3
```

- **Readiness** определяет, готов ли под принимать трафик. Пока проба не пройдена, Service не направляет на под запросы.
- **Liveness** определяет, жив ли контейнер. После трёх неудачных проверок подряд Kubernetes перезапускает контейнер.
- Заголовок `Host: 127.0.0.1` нужен, так как Nextcloud отклоняет запросы с доменов, не входящих в `NEXTCLOUD_TRUSTED_DOMAINS`.
- У liveness-пробы большая начальная задержка (300 с): при старте Nextcloud несколько минут выполняет установку, и при маленькой задержке Kubernetes перезапускал бы контейнер посреди установки.

Пробы и подключённые источники переменных в `kubectl describe pod`:

![Пробы и переменные пода Nextcloud](screenshots/nextcloud_probes_describe.png)

### Проверка работоспособности после всех изменений

Оба пода в состоянии `Running`, Nextcloud доступен и работает:

![Поды после изменений](screenshots/pods_after_changes.png)

![Nextcloud после изменений](screenshots/nextcloud_files_after_changes.png)

### Изменение количества реплик PostgreSQL

```bash
kubectl scale deployment postgres --replicas=0
kubectl get pods
kubectl scale deployment postgres --replicas=1
kubectl rollout status deployment/postgres
kubectl get pods
```

При масштабировании в 0 под PostgreSQL удаляется, при возврате в 1 создаётся новый под (с новым именем).

![Масштабирование PostgreSQL](screenshots/postgres_scale_0_1.png)

После этого Nextcloud перестаёт открываться:

![Nextcloud недоступен после масштабирования](screenshots/nextcloud_unavailable_after_scale.png)

В событиях кластера (`kubectl get events`) видна вся цепочка: Nextcloud начинает отвечать ошибкой 500, readiness-проба проваливается и под исключается из балансировки Service, затем проваливается liveness-проба, и Kubernetes перезапускает контейнер Nextcloud. После перезапуска Nextcloud заново выполняет установку в пустую базу и снова становится доступен, но все ранее созданные данные потеряны.

---

## Ответы на вопросы

### Вопрос 1. Важен ли порядок выполнения манифестов? Почему?

Строгий порядок не обязателен, но есть зависимость: Deployment ссылается на ConfigMap и Secret, из которых берёт переменные окружения. Если Deployment создать раньше, под не сможет запустить контейнер и будет находиться в состоянии `CreateContainerConfigError`, пока нужные объекты не появятся. После их создания Kubernetes сам доведёт под до рабочего состояния, так как постоянно приводит кластер к описанному в манифестах состоянию.

Порядок Service и Deployment значения не имеет: Service связан с подами только через селектор меток (`app: postgres`) и подхватит подходящие поды в любой момент.

Поэтому рекомендуется сначала создавать конфигурационные объекты (ConfigMap, Secret), затем Service и Deployment.

### Вопрос 2. Что и почему произойдёт, если отскейлить количество реплик postgres-deployment в 0, затем обратно в 1, после чего попробовать снова зайти на Nextcloud?

При масштабировании в 0 под PostgreSQL удаляется вместе со всеми данными: постоянное хранилище не настроено, база хранится в файловой системе контейнера. При возврате в 1 создаётся новый под с пустой базой данных.

Nextcloud об этом не знает: он считает, что уже установлен, и пытается работать со своими данными в базе. Но база теперь пустая, поэтому Nextcloud выдаёт ошибку и перестаёт открываться.

Однако Nextcloud восстановился благодаря liveness-пробе: она зафиксировала ошибки и перезапустила контейнер, после чего Nextcloud выполнил установку заново. Однако мой пробный файл был потерян. 

Чтобы данные сохранялись при пересоздании подов, необходимо использовать постоянное хранилище — PersistentVolume и PersistentVolumeClaim — для каталога данных PostgreSQL (`/var/lib/postgresql/data`) и для Nextcloud (`/var/www/html`).

