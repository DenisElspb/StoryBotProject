## Жанры: использование

Краткая инструкция по работе с жанрами и `GenreManager`.

### Где хранится конфигурация
- Файл: `prompts/genres.yaml`
- Поля жанра: `tone`, `setting`, `goal`, `scene_length` (short|medium|long)

### Инициализация менеджера
```python
from src.services import GenreManager

genre_manager = GenreManager()  # читает prompts/genres.yaml
```

### Базовые операции
- Получить жанр:
```python
fantasy = genre_manager.get("fantasy")
```

- Проверить существование без исключения:
```python
maybe = genre_manager.try_get("unknown")  # None, если нет
```

- Получить список имён жанров:
```python
names = genre_manager.list_names()  # ["fantasy", "horror", ...]
```

- Длина сцены по умолчанию:
```python
default_len = genre_manager.default_scene_length()  # "medium"
```

### Для подстановки в промпт
```python
params = fantasy.to_prompt_params()
# {
#   "genre": "fantasy",
#   "tone": "epic",
#   "setting": "medieval_fantasy",
#   "goal": "heroic_quest",
#   "scene_length": "medium",
# }
```

### Переопределение пути YAML
```python
genre_manager = GenreManager(yaml_path="/abs/path/genres.yaml")
```

### Интеграция
- Инициализируйте `GenreManager` при старте приложения и передавайте в места, где формируются промпты (будущий `PromptBuilder`).
- Разрешённые значения `scene_length`: `short`, `medium`, `long`.
- Добавление жанра: допишите секцию в `prompts/genres.yaml` и перезапустите бота либо вызовите `genre_manager.reload()`.
