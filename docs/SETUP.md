# Как поднять платформу у себя: гайд для команды

После этих шагов у вас на компьютере работает то же, что на демо:
- веб на http://localhost:3000;
- поиск кандидатов по вакансии: около 1 150 английских резюме, 5 ранкеров, по умолчанию `ltr`;
- карточки резюме и загрузка новых;
- радар рынка с прогнозом на 2027.

Время: 20–30 минут, большая часть уходит на первую сборку Docker.

---

## 0. Что понадобится

| Что | Зачем | Где взять |
|---|---|---|
| Docker Desktop, запущенный | Все сервисы работают в контейнерах | docker.com/products/docker-desktop |
| Git | Скачать код | git-scm.com (на Windows вместе с ним ставится **Git Bash**) |
| 4 ГБ памяти для Docker, ~5 ГБ на диске | Сборка образов и индекс поиска | Docker Desktop → Settings → Resources |
| Два файла от Армана: `hr_db.sql.gz` (~2.5 МБ) и `models_team.tar.gz` (~25 МБ) | База и модели: их нет в git | Личное сообщение в командном чате |

**Почему данных нет в репозитории.** Репозиторий публичный.
- В базе лежат резюме реальных людей. Даже анонимизированные, это персональные данные.
- Модели слишком большие для git.

Поэтому код берём из GitHub, а данные получаем отдельно и только внутри команды.

**Windows:** все команды ниже выполняйте в **Git Bash**, а не в PowerShell. Иначе не сработают `cp`, `tar` и `gunzip`.

---

## 1. Скачать код

```bash
git clone https://github.com/ArmanGOAT/HR_platform.git
cd HR_platform
```

Если репозиторий уже есть, просто обновите его: `git pull`.

**Mac:** не кладите проект в папку, которую синхронизирует iCloud (Desktop или Documents с включённым iCloud Drive). Docker иногда не может прочитать такие файлы. Подойдёт, например, `~/projects`.

---

## 2. Создать `.env`

```bash
cp .env.example .env
```

Откройте `.env` в редакторе и заполните:

| Переменная | Что поставить |
|---|---|
| `POSTGRES_PASSWORD` | Любой пароль |
| `MINIO_ROOT_PASSWORD` | Любой пароль, **не короче 8 символов** |
| `PERSON_KEY_SECRET` | Случайная строка из 64 hex-символов (команда ниже) |
| `TG_API_ID`, `TG_API_HASH` | Оставьте пустыми: нужны только для сбора из Telegram |

Сгенерировать `PERSON_KEY_SECRET`:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

`.env` никогда не коммитим, он уже в `.gitignore`.

---

## 3. Положить модели

Распакуйте архив моделей **в корень проекта** (туда, где лежит `docker-compose.yml`). Пример для архива в `~/Downloads`:

```bash
tar -xzf ~/Downloads/models_team.tar.gz
```

Проверьте, что появились нужные файлы:

```bash
ls models/encoder/v2 models/ltr
```

Должно быть:
- в `models/encoder/v2`: `config.json`, `index.npz`, `vocab.json`, `weights.npz`;
- в `models/ltr`: `weights.json`.

---

## 4. Запустить сервисы

```bash
docker compose up -d --build
```

Первая сборка занимает 5–15 минут. Проверить, что всё поднялось:

```bash
docker compose ps
```

```bash
curl -s http://localhost:8000/api/health
```

В ответе должно быть `"status": "ok"`. Если `curl` нет, откройте эту ссылку в браузере.

---

## 5. Залить базу

Сервисы уже запущены, база пока пустая. Заливаем дамп (пример для файла в `~/Downloads`):

```bash
gunzip -c ~/Downloads/hr_db.sql.gz | docker compose exec -T postgres sh -c 'psql -q -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

Дамп сам пересоздаёт таблицы. Его можно заливать повторно, данные не задвоятся.

Затем перезапустите поиск, чтобы он сразу построил индекс (иначе он сам заметит новые резюме в течение 30 секунд):

```bash
docker compose restart search
```

---

## 6. Проверить, что всё работает

```bash
curl -s http://localhost:8000/api/stats
```

Ожидается `"total": 1962`, из них `"ready": 1943`.

```bash
curl -s http://localhost:8000/api/rankers
```

Ожидается `"default": "ltr"` и пять ранкеров: `keyword`, `bm25`, `encoder`, `hybrid`, `ltr`. Если ранкеров меньше, см. раздел 9.

Пробный поиск из терминала:

```bash
curl -s -X POST http://localhost:8000/api/search -H 'Content-Type: application/json' -d '{"query": "Backend developer: Python, Django, PostgreSQL, Docker, REST API", "top_k": 5}' | head -c 800
```

---

## 7. Пользоваться

Откройте **http://localhost:3000**.

| Страница | Что делать |
|---|---|
| **Search** | Вставьте текст любой IT-вакансии на английском и нажмите поиск. Там же можно переключить ранкер и сравнить выдачу |
| **Resumes** | Список резюме; карточка показывает разделы, навыки и язык |
| **Upload** | Загрузите PDF, DOCX или фото резюме. Через ~30 секунд оно появится в поиске |
| **Market** | Радар: какие профессии и навыки нужны, сколько кандидатов и прогноз на 2027 |

**Что важно знать:**
- Ищутся только **английские** резюме, это ограничение MVP.
- Оригиналы файлов в архив не входят, в базе только анонимизированный текст. Поиск и карточки работают без них.
- Ваш `PERSON_KEY_SECRET` отличается от Арманова. Если вы загрузите резюме человека, который уже есть в базе, система не поймёт, что это один и тот же человек. Для демо это не важно.

---

## 8. Остановить и сбросить

| Действие | Команда |
|---|---|
| Остановить, данные сохраняются | `docker compose stop` |
| Запустить снова | `docker compose up -d` |
| Удалить контейнеры, данные сохраняются | `docker compose down` |
| Удалить всё вместе с базой | `docker compose down -v`, затем снова шаги 4 и 5 |
| После `git pull` с изменениями в коде | `docker compose up -d --build` |

---

## 9. Если что-то не так

| Симптом | Причина и решение |
|---|---|
| `port is already allocated` (3000, 8000 или 9001) | Порт занят другой программой. Закройте её или остановите старые контейнеры: `docker compose down` |
| `/api/rankers` показывает только `keyword` и `bm25` | Не найдены модели. Проверьте шаг 3: папка `models/` должна лежать рядом с `docker-compose.yml`. Потом `docker compose restart search` |
| `/api/stats` показывает `total: 0` | База не залита: повторите шаг 5 |
| Поиск возвращает пустой список | Подождите 30 секунд или выполните `docker compose restart search`. Логи: `docker compose logs search --tail 50` |
| Ошибка `MINIO_ROOT_PASSWORD` или minio не стартует | Пароль короче 8 символов: поправьте `.env` и выполните `docker compose up -d` |
| Mac: `operation not permitted` или Docker не видит файлы | Проект в папке iCloud. Перенесите его (шаг 1) или в Finder выберите «Keep Downloaded» |
| Windows: `gunzip`, `tar` или `cp` не найдены | Вы в PowerShell. Откройте Git Bash |
| Сайт открылся, но выглядит старым | Жёсткое обновление страницы: Cmd+Shift+R (Mac) или Ctrl+F5 (Windows) |

Общая диагностика:

```bash
docker compose ps
```

```bash
docker compose logs gateway search ingest --tail 30
```

---

## 10. Правила для данных

- Файлы `hr_db.sql.gz` и `models_team.tar.gz` передаём **только внутри команды**: не в GitHub, не в открытые чаты, не в облако с публичной ссылкой.
- Никогда не коммитим `data/`, `models/`, `.env`, `*.session`, `resumes_pdfs/`. Всё это уже в `.gitignore`, не обходите его через `git add -f`.
- После защиты удалите дамп и модели у себя.

---

## Для Армана: как собрать архив для команды

Из корня проекта, сервисы запущены. Файлы складываются в `~/Downloads`, вне репозитория:

```bash
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --no-acl' | gzip > ~/Downloads/hr_db.sql.gz
```

```bash
tar -czf ~/Downloads/models_team.tar.gz models/encoder/v2 models/ltr
```

```bash
ls -lh ~/Downloads/hr_db.sql.gz ~/Downloads/models_team.tar.gz
```

В дамп входят:
- анонимизированные резюме, их разделы и навыки;
- вакансии;
- таблицы радара;
- отзывы.

Оригиналы файлов из MinIO в него не входят. В архив моделей входят только энкодер v2 (нужен ранкерам encoder и hybrid, а также для кандидатов `ltr`) и веса `ltr`.
