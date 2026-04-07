# Async Payment Processing Service 

Микросервис для асинхронной обработки платежей. Обеспечивает надежный прием платежных запросов, эмуляцию процессинга через очередь сообщений и гарантированную доставку результата клиенту через Webhook-уведомления.

Проект спроектирован с упором на отказоустойчивость, работу под высокой нагрузкой и консистентность данных при сбоях инфраструктуры.

## Ключевые архитектурные решения

* **Идемпотентность API (Атомарный Upsert):** Защита от дублей реализована на уровне PostgreSQL через конструкцию `ON CONFLICT DO UPDATE SET ... RETURNING`. Это гарантирует отсутствие Race Conditions без дополнительных SELECT-запросов и блокировок пула. Сверяется не только ключ, но и payload запроса (возврат `409 Conflict` при несовпадении сумм/валют).
* **Outbox Pattern + LISTEN/NOTIFY:** Гарантированная публикация событий в брокер. Вместо ресурсоемкого Polling'а (цикличных запросов к БД), Relay-воркер мгновенно реагирует на события создания записей через нативный `pg_notify` PostgreSQL, используя сырой драйвер `asyncpg`.
* **Smart Retry System (RabbitMQ DLX + TTL):** Экспоненциальная задержка при недоступности Webhook-клиентов (2s, 4s, DLQ) реализована исключительно средствами брокера (через каскад очередей и Dead Letter Exchange). Консьюмер не простаивает в `asyncio.sleep` и не блокирует пул соединений.
* **Connection Pool Protection:** Транзакции БД открываются точечно, строго на момент изменения статусов. Долгие I/O операции (эмуляция процессинга, HTTP-вызовы) вынесены за пределы SQLAlchemy-сессий, что предотвращает исчерпание пула при высоких нагрузках.
* **Graceful Shutdown:** Воркеры корректно обрабатывают системные сигналы (`SIGTERM`, `SIGINT`), дожидаясь завершения публикации батчей и закрывая соединения с БД и RabbitMQ.

## Стек технологий

* **Web Framework:** FastAPI + Pydantic v2
* **Database & ORM:** PostgreSQL 15 + SQLAlchemy 2.0 (asyncpg) + Alembic
* **Message Broker:** RabbitMQ + FastStream
* **HTTP Client:** HTTPX
* **Testing:** Pytest + pytest-asyncio (с изоляцией транзакций)
* **Инфраструктура:** Docker, Docker Compose

## Запуск проекта

### 1. Подготовка окружения
Склонируйте репозиторий и создайте файл переменных окружения на основе примера:
```bash
cp .env.example .env
```
(При необходимости измените API_KEY в файле .env на надежный ключ).

2. Запуск через Docker Compose
Проект полностью докеризирован. Запуск одной командой:

``` Bash
docker-compose up --build -d
```
Примечание: Миграции базы данных (Alembic) накатываются автоматически при старте контейнера api.

3. Проверка работоспособности
Убедитесь, что все контейнеры запущены и здоровы (healthy):

``` Bash
docker-compose ps
```
Документация OpenAPI (Swagger) доступна по адресу:
http://localhost:8000/api/docs

Использование API
Все эндпоинты защищены статическим ключом авторизации. Передавайте его в заголовке X-API-Key.

Создание платежа
POST /api/v1/payments

Headers:

X-API-Key: <Ваш API ключ из .env>

Idempotency-Key: unique-string-123

Body:

``` JSON
{
  "amount": 100.50,
  "currency": "RUB",
  "description": "Оплата заказа #42",
  "metadata": {"user_id": 12345},
  "webhook_url": "[https://webhook.site/your-custom-url](https://webhook.site/your-custom-url)"
}
```
Получение информации о платеже
GET /api/v1/payments/{payment_id}

Headers:

X-API-Key: <Ваш API ключ из .env>

Тестирование
Проект покрыт интеграционными тестами с изолированными транзакциями БД. Тесты можно запустить внутри работающего контейнера api:

``` Bash
docker-compose exec api pytest tests/ -v
```
Тесты проверяют:

Идемпотентность создания платежей и защиту от коллизий (409 Conflict).

Транзакционную целостность паттерна Outbox.

Работу стейт-машины и механизма Retry в RabbitMQ (через TestRabbitBroker).

Структура проекта
``` Plaintext
├── alembic/                # Миграции БД
├── app/
│   ├── api/                # FastAPI роутеры и зависимости
│   ├── core/               # Конфигурация Pydantic Settings
│   ├── db/                 # Модели SQLAlchemy и подключение
│   ├── schemas/            # Схемы валидации Pydantic v2
│   ├── services/           # Бизнес-логика (Domain Layer)
│   └── workers/            # FastStream Consumer и Outbox Relay
├── tests/                  # Pytest интеграционные тесты
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── .env.example
```
