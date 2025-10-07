# TODO: Внедрение контроля длины и завершенности сцен

**Дата создания:** 7 октября 2025
**Статус:** В работе
**Приоритет:** Критический

---

## 🎯 Цель

Решить проблему: ИИ не соблюдает минимальную и максимальную длину сообщения, обрывает предложения на середине.

---

## ✅ Подтвержденные решения

1. **Служебные маркеры** - использовать гибридно (в промпте как подсказка, НЕ передавать в stop)
2. **LiteLLM** - НЕ внедрять (Polza.ai уже выполняет роль шлюза)
3. **Structured Outputs** - ТОЛЬКО для канона, НЕ для художественной прозы
4. **Изменение сигнатур** - обязательно делать (критично для догенерации)

---

## 📋 ЭТАП 1: Расширение базовой абстракции провайдера

### 1.1 Создать структуру результата генерации

**Файл:** `src/services/ai/base.py`

- [ ] Добавить импорт `from dataclasses import dataclass`
- [ ] Создать dataclass `GenerationResult`:
  ```python
  @dataclass
  class GenerationResult:
      text: str                          # Сгенерированный текст
      finish_reason: str                 # "stop" | "length" | "content_filter"
      usage: dict                        # {"prompt_tokens": N, "completion_tokens": M, "total_tokens": K}
      raw_response: Any = None           # Оригинальный ответ API (для отладки)
  ```
- [ ] Экспортировать в `__all__`

### 1.2 Обновить интерфейс `AIProvider`

**Файл:** `src/services/ai/base.py`

- [ ] Изменить сигнатуру `generate_scene()`:
  - Было: `-> str`
  - Стало: `-> GenerationResult`
- [ ] Изменить сигнатуру `update_canon()`:
  - Было: `-> str`
  - Стало: `-> GenerationResult`
- [ ] Добавить опциональный параметр `stop_sequences: Optional[List[str]] = None` в оба метода
- [ ] Добавить опциональный параметр `response_format: Optional[dict] = None` в оба метода
- [ ] Обновить docstrings с описанием новых параметров

### 1.3 Обновить `OpenAIProvider`

**Файл:** `src/services/ai/openai.py`

- [ ] Импортировать `GenerationResult` из `.base`
- [ ] Обновить метод `generate_scene()`:
  - Возвращать `GenerationResult` вместо `str`
  - Поддержать параметр `stop_sequences` (передавать в `stop=...`)
  - Поддержать параметр `response_format` (для Structured Outputs)
  - Извлекать `finish_reason` из `resp.choices[0].finish_reason`
  - Извлекать `usage` из `resp.usage.model_dump()`
- [ ] Обновить метод `update_canon()` аналогично
- [ ] Обновить метод `_complete()`:
  - Возвращать `GenerationResult`
  - Маппинг `finish_reason`: OpenAI → наш формат
    - `"stop"` → `"stop"`
    - `"length"` → `"length"` (max_tokens достигнут)
    - `"content_filter"` → `"content_filter"`
- [ ] Обновить логирование: добавить вывод `finish_reason` и `usage`
- [ ] Убрать логику повторного запроса при пустом ответе (перенести на уровень выше)

### 1.4 Обновить `MockProvider`

**Файл:** `src/services/ai/mock.py`

- [ ] Импортировать `GenerationResult`
- [ ] Обновить `generate_scene()`:
  - Возвращать `GenerationResult` с моковыми данными
  - `finish_reason="stop"`
  - `usage={"prompt_tokens": 10, "completion_tokens": 50, "total_tokens": 60}`
- [ ] Обновить `update_canon()` аналогично

---

## 📋 ЭТАП 2: Динамический расчет max_tokens

### 2.1 Создать калькулятор токенового бюджета

**Файл:** `src/services/ai/token_budget.py` (новый)

- [ ] Создать класс `TokenBudgetCalculator`:
- [ ] Метод `estimate_tokens(text: str) -> int`:
  - Грубая оценка: `len(text.split()) * 1.3` (для русского языка)
  - Для точности можно использовать `tiktoken` (опционально)
- [ ] Метод `calculate_max_tokens(genre: str, progress_stage: str, idea_tokens: int, base_max_tokens: int) -> int`:
  - Базовая логика:
    ```python
    # Коэффициенты по длине идеи
    if idea_tokens < 30:      # короткая идея (1-2 предложения)
        idea_multiplier = 0.6
    elif idea_tokens < 80:    # средняя идея (3-4 предложения)
        idea_multiplier = 0.8
    else:                     # развернутая идея (5-6 предложений)
        idea_multiplier = 1.0

    # Коэффициенты по стадии прогресса
    stage_multipliers = {
        "Начало истории": 0.8,
        "Развитие событий": 1.0,
        "Кульминация": 1.1,
        "Развязка": 0.9,
        "Завершение": 0.7
    }

    stage_mult = stage_multipliers.get(progress_stage, 1.0)

    # Итоговый расчет
    dynamic_max = int(base_max_tokens * idea_multiplier * stage_mult)

    # Ограничения
    min_allowed = 150  # минимум для осмысленной сцены
    max_allowed = base_max_tokens  # не превышать жанровый лимит

    return max(min_allowed, min(dynamic_max, max_allowed))
    ```
- [ ] Добавить логирование расчетов (DEBUG level)
- [ ] Создать docstrings с примерами

### 2.2 Интегрировать в AIService

**Файл:** `src/services/ai/service.py`

- [ ] Добавить импорт `from .token_budget import TokenBudgetCalculator`
- [ ] В `__init__` создать экземпляр:
  ```python
  self._budget_calculator = TokenBudgetCalculator()
  ```
- [ ] В методе `generate_scene_text()`:
  - Оценить токены идеи: `idea_tokens = self._budget_calculator.estimate_tokens(idea_text)`
  - Вычислить динамический max_tokens:
    ```python
    dynamic_max_tokens = self._budget_calculator.calculate_max_tokens(
        genre=genre_name,
        progress_stage=progress_stage,
        idea_tokens=idea_tokens,
        base_max_tokens=genre_settings.max_tokens
    )
    ```
  - Передать `dynamic_max_tokens` вместо `genre_settings.max_tokens`
  - Логировать: `"Token budget: idea={idea_tokens} → max_tokens={dynamic_max_tokens}"`

---

## 📋 ЭТАП 3: Служебные маркеры (гибридный подход)

### 3.1 Определить маркеры в конфиге

**Файл:** `src/config.py`

- [ ] Добавить константу:
  ```python
  # Служебный маркер завершения сцены (используется в промпте как подсказка)
  SCENE_END_MARKER = "[КОНЕЦ_СЦЕНЫ]"
  ```
- [ ] Добавить комментарий: "Не передается в stop_sequences, только в промпте"

### 3.2 Обновить шаблон сцены

**Файл:** `prompts/templates/scene.j2`

- [ ] В разделе "Правила формата" изменить пункт 5:
  - Было: `5) Соблюдай длину: ориентируйся на {{ word_min }}–{{ word_max }} слов.`
  - Стало:
    ```
    5) Длина: строго {{ word_min }}–{{ word_max }} слов.
    6) КРИТИЧНО: Всегда завершай последнее предложение полностью (точка, восклицательный/вопросительный знак).
    7) В конце сцены можешь поставить маркер [КОНЕЦ_СЦЕНЫ] (он будет удален при публикации).
    ```
- [ ] Перенумеровать последующие пункты

### 3.3 Обновить жанровые промпты

**Файл:** `src/services/genre_prompts.py`

- [ ] Во ВСЕХ жанрах добавить в "КЛЮЧЕВЫЕ ПРИНЦИПЫ":
  ```
  5. В конце сцены можешь использовать маркер [КОНЕЦ_СЦЕНЫ] для явного обозначения завершения.
  6. Маркер ставь ТОЛЬКО после полного предложения с точкой.
  ```
- [ ] Жанры для обновления:
  - [ ] Фэнтези (строка ~45)
  - [ ] Научная фантастика (строка ~91)
  - [ ] Романтика (строка ~136)
  - [ ] Хоррор (строка ~184)
  - [ ] Детектив (строка ~231)
  - [ ] Детские рассказы (строка ~278)

### 3.4 Создать модуль пост-обработки

**Файл:** `src/services/ai/postprocessing.py` (новый)

- [ ] Создать функцию `strip_scene_markers(text: str, marker: str = "[КОНЕЦ_СЦЕНЫ]") -> str`:
  ```python
  def strip_scene_markers(text: str, marker: str = "[КОНЕЦ_СЦЕНЫ]") -> str:
      """Удалить служебные маркеры из текста сцены.

      Args:
          text: Текст сцены, возможно содержащий маркеры
          marker: Служебный маркер для удаления

      Returns:
          Очищенный текст без маркеров
      """
      return text.replace(marker, "").strip()
  ```
- [ ] Добавить поддержку списка маркеров (на будущее)
- [ ] Создать функцию `clean_scene_text(text: str) -> str`:
  - Удалить маркеры
  - Удалить лишние пробелы/переводы строк
  - Вернуть очищенный текст

### 3.5 Применить пост-обработку

**Файл:** `src/services/game_engine.py`

- [ ] Добавить импорт: `from src.services.ai.postprocessing import clean_scene_text`
- [ ] В методе `process_turn()` после генерации сцены (строка ~158):
  ```python
  public_scene = ai.generate_scene_text(...)  # возвращает GenerationResult

  # Очистить от служебных маркеров
  clean_text = clean_scene_text(public_scene.text)

  # Проверяем, что AI вернул непустой текст
  if not clean_text or not clean_text.strip():
      raise AIProviderError("AI returned empty scene text")
  ```
- [ ] Использовать `clean_text` вместо `public_scene` при сохранении

---

## 📋 ЭТАП 4: Обработка finish_reason и догенерация

### 4.1 Создать модуль проверки завершенности

**Файл:** `src/services/ai/completion_check.py` (новый)

- [ ] Функция `is_sentence_complete(text: str) -> bool`:
  ```python
  import re

  def is_sentence_complete(text: str) -> bool:
      """Проверить, завершено ли последнее предложение.

      Проверяет:
      - Окончание на .!?
      - Закрытие кавычек/скобок
      - Отсутствие обрыва на союзе/предлоге
      """
      if not text:
          return False

      text = text.rstrip()

      # Должно заканчиваться на знак препинания
      if not re.search(r'[.!?…]$', text):
          return False

      # Проверка парности кавычек (простая эвристика)
      quote_chars = '«»""„"'
      for open_q, close_q in [('«', '»'), ('"', '"'), ('„', '"')]:
          if text.count(open_q) != text.count(close_q):
              return False

      # Проверка парности скобок
      if text.count('(') != text.count(')'):
          return False

      # Не должно заканчиваться на союз + точка (признак обрыва)
      incomplete_endings = [
          r'\b(и|а|но|да|или|либо|то|что|чтобы|как|когда)\.$',
          r'\b(в|на|с|к|по|для|у|о|об|от|до)\.$',
      ]
      for pattern in incomplete_endings:
          if re.search(pattern, text, re.IGNORECASE):
              return False

      return True
  ```
- [ ] Создать тесты для функции

### 4.2 Создать оркестратор догенерации

**Файл:** `src/services/ai/completion_orchestrator.py` (новый)

- [ ] Импорты:
  ```python
  from typing import List, Dict
  from .base import AIProvider, GenerationResult
  from .completion_check import is_sentence_complete
  ```
- [ ] Создать класс `CompletionOrchestrator`:
- [ ] Метод `generate_complete_scene(...)`:
  ```python
  def generate_complete_scene(
      self,
      provider: AIProvider,
      messages: List[Dict[str, str]],
      temperature: float,
      max_tokens: int,
      top_p: float,
      max_retries: int = 3,
      logger = None
  ) -> GenerationResult:
      """Генерировать сцену до полного завершения предложения.

      Алгоритм:
      1. Делаем первичную генерацию
      2. Если finish_reason == "length" И предложение не завершено:
         - Делаем continue-запрос с меньшим max_tokens
         - Склеиваем результаты
         - Повторяем до завершения или max_retries
      3. Возвращаем финальный GenerationResult
      """
      accumulated_text = ""
      total_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
      attempt = 0

      while attempt < max_retries:
          # Первая генерация или продолжение
          if attempt == 0:
              result = provider.generate_scene(
                  messages=messages,
                  temperature=temperature,
                  max_tokens=max_tokens,
                  top_p=top_p
              )
          else:
              # Continue: добавляем предыдущий текст в контекст
              continue_messages = messages + [
                  {"role": "assistant", "content": accumulated_text},
                  {"role": "user", "content": "Продолжи последнее предложение до конца."}
              ]
              # Меньший лимит для догенерации (достаточно завершить предложение)
              continue_max = min(100, max_tokens // 2)
              result = provider.generate_scene(
                  messages=continue_messages,
                  temperature=temperature,
                  max_tokens=continue_max,
                  top_p=top_p
              )

          # Накапливаем текст и статистику
          accumulated_text += result.text
          for key in total_usage:
              total_usage[key] += result.usage.get(key, 0)

          if logger:
              logger.info(
                  f"Generation attempt {attempt + 1}: "
                  f"finish_reason={result.finish_reason}, "
                  f"text_len={len(result.text)}, "
                  f"complete={is_sentence_complete(accumulated_text)}"
              )

          # Проверка условий завершения
          if result.finish_reason == "stop":
              break  # ИИ сам решил остановиться

          if result.finish_reason == "length":
              if is_sentence_complete(accumulated_text):
                  break  # Предложение завершено, хватит
              else:
                  attempt += 1
                  continue  # Нужна догенерация

          if result.finish_reason == "content_filter":
              break  # Не продолжаем при фильтре

          break  # Неизвестная причина, останавливаемся

      # Финальный результат
      return GenerationResult(
          text=accumulated_text,
          finish_reason=result.finish_reason,
          usage=total_usage,
          raw_response=None
      )
  ```
- [ ] Аналогичный метод `update_complete_canon(...)`

### 4.3 Интегрировать оркестратор в AIService

**Файл:** `src/services/ai/service.py`

- [ ] Импорт: `from .completion_orchestrator import CompletionOrchestrator`
- [ ] В `__init__` создать:
  ```python
  self._orchestrator = CompletionOrchestrator()
  ```
- [ ] В `generate_scene_text()`:
  - Заменить прямой вызов `self._provider.generate_scene(...)`
  - На: `self._orchestrator.generate_complete_scene(provider=self._provider, ...)`
  - Использовать `result.text` вместо простой строки
- [ ] В `update_canon_text()`:
  - Использовать `self._orchestrator.update_complete_canon(...)`

---

## 📋 ЭТАП 5: Structured Outputs для канона

### 5.1 Создать JSON-схемы

**Файл:** `src/services/ai/schemas.py` (новый)

- [ ] Создать схему для канона:
  ```python
  CANON_UPDATE_SCHEMA = {
      "type": "object",
      "properties": {
          "canon_summary": {
              "type": "string",
              "description": "Краткое резюме текущего состояния истории"
          },
          "key_events": {
              "type": "array",
              "items": {"type": "string"},
              "description": "Ключевые события из новой сцены"
          },
          "active_characters": {
              "type": "array",
              "items": {"type": "string"},
              "description": "Персонажи, упомянутые в сцене"
          }
      },
      "required": ["canon_summary", "key_events", "active_characters"],
      "additionalProperties": False
  }
  ```
- [ ] Создать функцию-хелпер:
  ```python
  def get_openai_response_format(schema: dict) -> dict:
      """Конвертировать схему в формат OpenAI Structured Outputs."""
      return {
          "type": "json_schema",
          "json_schema": {
              "name": "canon_update",
              "strict": True,
              "schema": schema
          }
      }
  ```

### 5.2 Обновить шаблон канона

**Файл:** `prompts/templates/summary.j2`

- [ ] Добавить в конце инструкции:
  ```
  Формат ответа: JSON с полями:
  - canon_summary: краткое резюме (2-3 абзаца)
  - key_events: массив ключевых событий из сцены
  - active_characters: массив упомянутых персонажей
  ```

### 5.3 Использовать Structured Outputs для канона

**Файл:** `src/services/ai/service.py`

- [ ] Импорт: `from .schemas import CANON_UPDATE_SCHEMA, get_openai_response_format`
- [ ] Импорт: `import json`
- [ ] В методе `update_canon_text()`:
  ```python
  # Генерация с JSON Schema
  result = self._orchestrator.update_complete_canon(
      provider=self._provider,
      messages=messages,
      temperature=self._default_temperature,
      max_tokens=self._default_max_tokens,
      top_p=self._default_top_p,
      response_format=get_openai_response_format(CANON_UPDATE_SCHEMA),
      logger=self._logger
  )

  # Парсинг JSON
  try:
      canon_data = json.loads(result.text)
      canon_text = canon_data["canon_summary"]
  except (json.JSONDecodeError, KeyError) as e:
      self._logger.error(f"Failed to parse canon JSON: {e}")
      # Fallback: использовать как есть
      canon_text = result.text

  # Пост-модерация
  post = self._filter.check_text(canon_text)
  if not post.allowed:
      raise ContentPolicyError(...)

  return canon_text
  ```

### 5.4 Поддержка в провайдере

**Файл:** `src/services/ai/openai.py`

- [ ] В методе `_complete()`:
  - Добавить параметр `response_format: Optional[dict] = None`
  - Передавать в API:
    ```python
    resp = self._client.chat.completions.create(
        model=self._model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        top_p=top_p,
        stop=stop_sequences,
        response_format=response_format,  # ← добавить
        stream=self._stream,
    )
    ```

---

## 📋 ЭТАП 6: Обновление зависимых компонентов

### 6.1 Обновить GameEngine

**Файл:** `src/services/game_engine.py`

- [ ] Обновить вызовы `ai.generate_scene_text()`:
  - Было: `public_scene = ai.generate_scene_text(...)`
  - Стало: результат уже `str` (AIService возвращает строку, внутри использует оркестратор)
- [ ] Обновить вызовы `ai.update_canon_text()` (аналогично)
- [ ] Убедиться, что пост-обработка с `clean_scene_text` применяется

### 6.2 Обновить тесты

**Файл:** `tests/test_ai_service.py` (если существует)

- [ ] Обновить моки для `GenerationResult`
- [ ] Добавить тесты для:
  - Догенерации при `finish_reason="length"`
  - Проверки завершенности предложений
  - Очистки служебных маркеров
  - Structured outputs для канона

### 6.3 Обновить документацию

**Файл:** `docs/TZ.md`

- [ ] Добавить раздел "Контроль длины и завершенности":
  ```markdown
  ## 🎨 Контроль качества генерации

  ### Длина сцен
  - Динамический расчет max_tokens от длины идеи и стадии прогресса
  - Короткая идея (1-2 предложения) → компактная сцена (60-150 токенов)
  - Развернутая идея (5-6 предложений) → полная сцена (200-400 токенов)

  ### Завершенность
  - Автоматическая догенерация при обрыве на max_tokens
  - Проверка завершенности последнего предложения
  - Гарантия полных предложений в публикации

  ### Служебные маркеры
  - ИИ может использовать [КОНЕЦ_СЦЕНЫ] для обозначения завершения
  - Маркеры удаляются перед публикацией
  - Не влияют на stop_sequences (только подсказка)
  ```

**Файл:** `docs/development_plan.md`

- [ ] Обновить раздел "AI интеграция":
  - Описать `GenerationResult`
  - Описать `CompletionOrchestrator`
  - Описать `TokenBudgetCalculator`
  - Описать Structured Outputs для канона

---

## 📋 ЭТАП 7: Тестирование и валидация

### 7.1 Создать smoke-тест длины

**Файл:** `scripts/smoke_length_control.py` (новый)

- [ ] Тест для каждого жанра:
  - Короткая идея (15 слов) → проверить длину сцены (80-180 слов)
  - Средняя идея (40 слов) → проверить длину сцены (150-280 слов)
  - Длинная идея (80 слов) → проверить длину сцены (250-400 слов)
- [ ] Проверка завершенности:
  - Сцена заканчивается на .!?
  - Кавычки/скобки закрыты
  - Нет обрыва на союзах
- [ ] Проверка маркеров:
  - Если маркер есть в ответе ИИ, он удаляется при публикации
- [ ] Статистика finish_reason:
  - Сколько раз `stop`
  - Сколько раз `length` (требуется догенерация)
  - Среднее количество попыток догенерации

### 7.2 Добавить метрики в AIService

**Файл:** `src/services/ai/service.py`

- [ ] Добавить счетчики:
  ```python
  self._stats = {
      "total_scenes": 0,
      "finish_stop": 0,
      "finish_length": 0,
      "dogenerations": 0,
      "avg_tokens": 0
  }
  ```
- [ ] Обновлять после каждой генерации
- [ ] Логировать статистику каждые 10 генераций (INFO level)

### 7.3 Проверить работу с Polza.ai

**Файл:** `scripts/test_full_flow.py` (новый или обновить существующий)

- [ ] Полный цикл:
  - Создать историю (жанр: Фэнтези)
  - Добавить короткую идею → проверить сцену
  - Добавить длинную идею → проверить сцену
  - Обновить канон → проверить JSON формат
- [ ] Проверить логи:
  - Видны параметры `max_tokens` (динамические)
  - Виден `finish_reason`
  - Видна догенерация (если была)

---

## 📋 ЭТАП 8: Финализация и деплой

### 8.1 Проверить линтеры

- [ ] Запустить `mypy`:
  ```bash
  mypy src/services/ai/
  ```
- [ ] Запустить `flake8`:
  ```bash
  flake8 src/services/ai/
  ```
- [ ] Исправить все ошибки типизации

### 8.2 Обновить requirements.txt

- [ ] Проверить зависимости:
  - `openai` - актуальная версия
  - `tiktoken` - если используется для точного подсчета токенов (опционально)

### 8.3 Создать миграцию (если нужно)

- [ ] Проверить, нужны ли изменения БД (вероятно нет)

### 8.4 Обновить README

**Файл:** `README.md`

- [ ] Добавить секцию "Контроль качества генерации":
  - Динамическая длина сцен
  - Автоматическая догенерация
  - Structured Outputs для канона

### 8.5 Коммит изменений

- [ ] Проверить `git status`
- [ ] Staged файлы:
  ```bash
  git add src/services/ai/
  git add src/services/game_engine.py
  git add prompts/templates/
  git add src/services/genre_prompts.py
  git add docs/
  git add scripts/smoke_length_control.py
  ```
- [ ] Коммит (ТОЛЬКО ПОСЛЕ подтверждения пользователя):
  ```bash
  git commit -m "feat: Implement length control and completion orchestration

  - Add GenerationResult with finish_reason tracking
  - Implement dynamic max_tokens calculation
  - Add completion orchestrator with auto-continuation
  - Add scene end markers (hybrid approach)
  - Implement Structured Outputs for canon updates
  - Add sentence completion validation
  - Update all AI provider interfaces
  "
  ```

---

## 📊 Чеклист готовности

### Критичные (должны быть выполнены)

- [ ] `GenerationResult` реализован и используется везде
- [ ] `TokenBudgetCalculator` вычисляет динамический max_tokens
- [ ] `CompletionOrchestrator` делает догенерацию при `finish_reason="length"`
- [ ] Проверка завершенности предложений работает
- [ ] Служебные маркеры удаляются перед публикацией
- [ ] Structured Outputs работает для канона
- [ ] Все тесты проходят

### Желательные (улучшают качество)

- [ ] Метрики и статистика логируются
- [ ] Smoke-тесты созданы и проходят
- [ ] Документация обновлена
- [ ] Линтеры не выдают ошибок

### Опциональные (можно отложить)

- [ ] Точный подсчет токенов через `tiktoken`
- [ ] Расширенная валидация JSON-схем
- [ ] Dashboard для мониторинга метрик

---

## 🎯 Приоритетный порядок выполнения

1. **ЭТАП 1** - Расширение базовой абстракции (критично, основа для всего)
2. **ЭТАП 4** - Догенерация и проверка завершенности (решает главную проблему)
3. **ЭТАП 2** - Динамический max_tokens (оптимизация расхода токенов)
4. **ЭТАП 3** - Служебные маркеры (улучшение подсказок ИИ)
5. **ЭТАП 5** - Structured Outputs для канона (улучшение качества)
6. **ЭТАП 6** - Обновление зависимых компонентов
7. **ЭТАП 7** - Тестирование
8. **ЭТАП 8** - Финализация

---

## ⏱️ Оценка времени

| Этап | Время | Зависимости |
|------|-------|-------------|
| ЭТАП 1 | 2-3 часа | - |
| ЭТАП 2 | 1-2 часа | ЭТАП 1 |
| ЭТАП 3 | 1 час | - |
| ЭТАП 4 | 3-4 часа | ЭТАП 1 |
| ЭТАП 5 | 2 часа | ЭТАП 1 |
| ЭТАП 6 | 1-2 часа | ЭТАП 1-5 |
| ЭТАП 7 | 2-3 часа | ЭТАП 1-6 |
| ЭТАП 8 | 1 час | ЭТАП 1-7 |
| **ИТОГО** | **13-18 часов** | - |

---

## 📝 Примечания

- Все изменения делаются с сохранением обратной совместимости где возможно
- Перед коммитом обязательно тестирование с реальным Polza.ai
- Логирование на уровне INFO для ключевых событий, DEBUG для деталей
- Следовать PEP8 и существующему стилю кода проекта
- Все docstrings на русском языке
- Использовать type hints везде

---

**Дата обновления:** 7 октября 2025
**Автор:** AI Assistant
**Статус:** Готов к выполнению
