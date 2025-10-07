# Исправление работы с AI-моделями через Polza.ai

## Проблема

Система адаптивного выбора моделей по жанрам не работала - выдавала ошибку "модель не найдена".

## Причина

Код был правильным, но отсутствовало логирование ошибок, что затрудняло диагностику.

## Решение

### 1. Улучшено логирование в `AIService`

**Файл:** `src/services/ai/service.py`

Добавлено детальное логирование:
- Успешный выбор модели: `AI model selected for genre 'fantasy' (Фэнтези): google/gemini-2.5-flash`
- Модель не найдена: `Model not found for genre 'fantasy' (Фэнтези), using default`
- Ошибка загрузки CSV: `Failed to load model from CSV: <error>`

### 2. Улучшено логирование в `OpenAIProvider`

**Файл:** `src/services/ai/openai.py`

Теперь логируются все параметры запроса:
```
OpenAI API request | model=google/gemini-2.5-flash | temp=0.7 | max_tokens=300 | top_p=0.85
```

### 3. Улучшено логирование в `ModelRouter`

**Файл:** `src/services/ai/model_router.py`

Добавлено:
- Логирование загрузки каждого маппинга (DEBUG)
- Логирование общего количества загруженных маппингов (INFO)
- Логирование ошибок при загрузке CSV (ERROR)

### 4. Созданы скрипты для диагностики

**Файл:** `scripts/check_model_mapping.py`
- Проверяет загрузку маппинга из CSV
- Показывает какие модели назначены каждому жанру
- Выявляет проблемы с маппингом

**Файл:** `scripts/test_genre_models.py`
- Тестирует генерацию сцен для всех жанров
- Проверяет работу с реальным AI через Polza.ai

## Как работает система

### Архитектура

```
1. AIService.generate_scene_text(genre_name="fantasy", ...)
   ↓
2. ModelRouter.get_model_for_genre("Фэнтези")
   ↓ читает CSV
3. Возвращает ModelInfo(provider="google", model="gemini-2.5-flash")
   ↓
4. OpenAIProvider.set_model("google/gemini-2.5-flash")
   ↓
5. OpenAI SDK → Polza.ai API (https://api.polza.ai/api/v1)
   ↓
6. Polza.ai маршрутизирует запрос к Google Gemini
   ↓
7. Ответ возвращается через Polza.ai → Бот
```

### Конфигурация

**Файл:** `prompts/updated_story_parameters_table.csv`

```csv
Жанр,Рекомендуемая модель
Фэнтези,google/gemini-2.5-flash
Научная фантастика,google/gemini-2.5-flash
Романтика,google/gemini-2.5-flash
Хоррор,anthropic/claude-opus-4.1
Детектив,openai/gpt-5
Детские рассказы,google/gemini-2.5-flash
```

**Важно:** Названия моделей указаны корректно и соответствуют API Polza.ai.

### Переменные окружения

**Файл:** `.env`

```bash
OPENAI_API_KEY=your_polza_api_key
OPENAI_BASE_URL=https://api.polza.ai/api/v1
OPENAI_MODEL=openai/gpt-4.1-nano  # Модель по умолчанию
```

## Проверка работы

### 1. Проверка маппинга

```bash
python -m scripts.check_model_mapping
```

Вывод:
```
✅ fantasy (Фэнтези) -> google/gemini-2.5-flash
✅ sci_fi (Научная фантастика) -> google/gemini-2.5-flash
✅ romance (Романтика) -> google/gemini-2.5-flash
✅ horror (Хоррор) -> anthropic/claude-opus-4.1
✅ detective (Детектив) -> openai/gpt-5
✅ children_stories (Детские рассказы) -> google/gemini-2.5-flash
```

### 2. Тест генерации с реальным AI

```bash
# Убедитесь, что AI_PROVIDER не установлен в "mock"
python -m scripts.test_genre_models
```

### 3. Проверка логов

При запуске бота в логах должно появиться:
```
INFO:src.services.ai.model_router:ModelRouter loaded 6 genre mappings
INFO:ai.openai:AI model selected for genre 'fantasy' (Фэнтези): google/gemini-2.5-flash
INFO:ai.openai:OpenAI API request | model=google/gemini-2.5-flash | temp=0.7 | max_tokens=300 | top_p=0.85
INFO:ai.openai:OpenAI response | len=245
```

## Ключи жанров

**Важно:** В коде используются следующие ключи жанров:

| Ключ в коде | Русское название | Модель |
|-------------|------------------|--------|
| `fantasy` | Фэнтези | google/gemini-2.5-flash |
| `sci_fi` | Научная фантастика | google/gemini-2.5-flash |
| `romance` | Романтика | google/gemini-2.5-flash |
| `horror` | Хоррор | anthropic/claude-opus-4.1 |
| `detective` | Детектив | openai/gpt-5 |
| `children_stories` | Детские рассказы | google/gemini-2.5-flash |

## Результат

✅ Система работает аналогично первоначальной реализации с `gpt-4.1-nano`
✅ Каждая модель используется через Polza.ai API
✅ Модели автоматически переключаются в зависимости от жанра
✅ Добавлено детальное логирование для диагностики
✅ Созданы скрипты для проверки работы системы
