# 🤖 Doc AI Assistant (Backend)

[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![pgvector](https://img.shields.io/badge/pgvector-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![Claude](https://img.shields.io/badge/Claude_API-D97757?style=for-the-badge&logo=anthropic&logoColor=white)](https://www.anthropic.com/)

> Проект ориентирован на production-подход и демонстрацию навыков работы с AI-интеграциями (RAG, векторный поиск, LLM API).

Асинхронный API-ассистент для работы с документами: загружаешь PDF/TXT, задаёшь вопросы на естественном языке — система находит релевантные фрагменты через векторный поиск и отвечает на основе содержимого документа (RAG — Retrieval-Augmented Generation).

---

## 🚀 Функционал

### 🔐 Auth & Security
* JWT-авторизация (access + refresh токены)
* Ротация refresh-токенов при каждом обновлении
* Reuse detection — при повторном использовании уже отозванного токена гасятся все токены юзера
* Пароли хэшируются через bcrypt

---

### 📄 Документы
* Загрузка PDF/TXT файлов
* Извлечение текста (PyPDF2)
* Список и удаление документов юзера
* Изоляция данных — юзер видит только свои документы

---

### ✂️ Chunking
* Recursive token-based разбивка текста на чанки (абзацы → строки → предложения → слова → токены)
* Подсчёт токенов через tiktoken
* Настраиваемый размер чанка и overlap между соседними чанками

---

### 🧠 Векторный поиск (RAG)
* Эмбеддинги через Voyage AI (`voyage-multilingual-2`)
* Хранение векторов в PostgreSQL через pgvector
* Поиск по cosine similarity — находит смысловые совпадения, а не только точные слова
* Asymmetric embeddings — документы и запросы кодируются раздельно для точности поиска

---

### 💬 Чат
* Сессии чата, привязанные к конкретному документу
* История переписки сохраняется и учитывается при генерации ответа
* Ответ генерируется Claude API на основе найденного контекста
* Промпт настроен так, чтобы модель не выдумывала факты вне документа

---

## 🛠 Стек технологий

* **Язык:** Python 3.12
* **Framework:** FastAPI (async)
* **ORM:** SQLAlchemy (async) + asyncpg
* **Миграции:** Alembic
* **БД:** PostgreSQL + pgvector
* **Auth:** PyJWT, bcrypt
* **AI:** Claude API (Anthropic), Voyage AI (эмбеддинги)
* **Контейнеризация:** Docker & Docker Compose

---

## 📂 Структура проекта

* **alembic/** — история миграций базы данных
* **app/** — основное приложение
  - **routers/** — эндпоинты (auth, documents, chat)
  - **models/** — ORM-модели (SQLAlchemy)
  - **schemas/** — Pydantic-схемы
  - **services/** — бизнес-логика (auth, документы, эмбеддинги, RAG, чат)
  - **config.py** — настройки (pydantic-settings)
  - **database.py** — настройка асинхронной БД
  - **main.py** — точка входа
* **docker-compose.yml** — PostgreSQL + FastAPI + миграции
* **Dockerfile** — сборка приложения

---

## ⚙️ Установка и запуск

### 🐳 Docker запуск (рекомендуется)

1. Клонировать репозиторий:
```bash
git clone https://github.com/Itelake/doc-ai-assistant.git
cd doc-ai-assistant
```

2. Создать `.env` файл:
```bash
cp .env.example .env
```

3. Заполнить `.env` (см. раздел ниже) — понадобятся ключи от [Anthropic](https://console.anthropic.com) и [Voyage AI](https://www.voyageai.com)

4. Запустить:
```bash
docker-compose up --build
```

Поднимаются сервисы: PostgreSQL (с pgvector), миграции, FastAPI-приложение.

---

## 🔐 Переменные окружения

**`.env`** — в корне проекта:
```env
POSTGRES_DB=doc_ai
POSTGRES_USER=your_user
POSTGRES_PASSWORD=your_password
DATABASE_URL=postgresql+asyncpg://your_user:your_password@localhost:5432/dbname

SECRET_KEY=your_secret_key
ANTHROPIC_API_KEY=your_anthropic_key
VOYAGE_API_KEY=your_voyage_key
```

---

## 📖 Документация API

* Swagger UI: [http://localhost:8000/docs](http://localhost:8000/docs)

| Метод | Эндпоинт | Описание |
|---|---|---|
| POST | `/auth/register` | Регистрация |
| POST | `/auth/login` | Логин, получение токенов |
| POST | `/auth/refresh` | Обновление токенов (ротация) |
| POST | `/auth/logout` | Отзыв refresh-токена |
| GET | `/auth/me` | Текущий юзер |
| POST | `/documents/upload` | Загрузка документа |
| GET | `/documents` | Список документов |
| DELETE | `/documents/{id}` | Удаление документа |
| POST | `/chat/sessions` | Создание чат-сессии по документу |
| GET | `/chat/sessions` | Список сессий |
| POST | `/chat/sessions/{id}/messages` | Вопрос → RAG-ответ |
| GET | `/chat/sessions/{id}/messages` | История переписки |

---

## 🔄 Пример сценария использования

1. Пользователь регистрируется и логинится
2. Загружает PDF-документ
3. Система парсит текст, разбивает на чанки, считает эмбеддинги
4. Пользователь создаёт чат-сессию по документу
5. Задаёт вопрос → система находит релевантные чанки → Claude генерирует ответ на их основе
6. История переписки сохраняется для следующих сообщений

---

## 🧩 Архитектура RAG-пайплайна

```
PDF/TXT → извлечение текста → recursive chunking → эмбеддинги (Voyage AI)
                                                            ↓
                                                     хранение в pgvector
                                                            ↓
Вопрос юзера → эмбеддинг вопроса → cosine similarity поиск → релевантные чанки
                                                            ↓
                                            контекст + вопрос → Claude API
                                                            ↓
                                                    сгенерированный ответ
```

## ⚠️ Ограничения

* Нет UI (только API)
* Эмбеддинги считаются синхронно при загрузке (для больших документов может занимать время)
* Нет rate limiting

---

## 🛣 Roadmap

* [ ] Тесты (pytest + httpx)
* [ ] Фоновая генерация эмбеддингов (Celery/BackgroundTasks) для больших документов
* [ ] Streaming-ответы в чате
* [ ] Rate limiting

---

## 📄 Лицензия

MIT License