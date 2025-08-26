## ERD и описание схемы БД

Эта документация отражает актуальную схему данных MVP, реализованную в ORM-моделях.

### ERD (Mermaid)

```mermaid
erDiagram
    USERS {
        int id PK
        bigint telegram_id UK
        string username
        string first_name
        string last_name
        datetime created_at
        datetime updated_at
    }

    GROUPS {
        int id PK
        bigint telegram_id UK
        string title
        string invite_link
        datetime created_at
        datetime updated_at
    }

    STORIES {
        int id PK
        string title
        text description
        enum status
        int group_id FK "nullable"
        text canon_summary
        int rounds_completed
        datetime created_at
        datetime updated_at
    }

    STEPS {
        int id PK
        int story_id FK
        int order_index
        enum step_type
        text user_idea_private "private"
        text public_text
        int author_user_id FK "nullable"
        datetime created_at
        datetime updated_at
    }

    QUEUE_ENTRIES {
        int id PK
        int story_id FK
        int user_id FK
        int position
        datetime created_at
        datetime updated_at
    }

    USERS ||--o{ STEPS : "author_user_id"
    STORIES ||--o{ STEPS : "story_id"
    GROUPS ||--o{ STORIES : "group_id"
    USERS ||--o{ QUEUE_ENTRIES : "user_id"
    STORIES ||--o{ QUEUE_ENTRIES : "story_id"
```

### Перечисления (Enum)
- StoryStatus: `draft | active | completed | archived`
- StepType: `user_idea_private | ai_continuation`

### Таблицы и поля

#### users
- id: int, PK, автоинкремент
- telegram_id: bigint, уникальный, индекс
- username: string(64), индекс, nullable
- first_name: string(128), nullable
- last_name: string(128), nullable
- created_at: datetime, not null
- updated_at: datetime, not null

#### groups
- id: int, PK, автоинкремент
- telegram_id: bigint, уникальный, индекс
- title: string(255), nullable
- invite_link: string(255), nullable
- created_at: datetime, not null
- updated_at: datetime, not null

#### stories
- id: int, PK, автоинкремент
- title: string(255), not null
- description: text, nullable
- status: enum(StoryStatus), default `active`
- group_id: int, FK → groups.id, nullable
- canon_summary: text, nullable
- rounds_completed: int, default 0
- created_at: datetime, not null
- updated_at: datetime, not null

#### steps
- id: int, PK, автоинкремент
- story_id: int, FK → stories.id, индекс
- order_index: int, индекс
- step_type: enum(StepType), not null
- user_idea_private: text, nullable (приватно, не публикуется)
- public_text: text, nullable (публичный текст публикации)
- author_user_id: int, FK → users.id, nullable
- created_at: datetime, not null
- updated_at: datetime, not null

#### queue_entries
- id: int, PK, автоинкремент
- story_id: int, FK → stories.id, индекс
- user_id: int, FK → users.id, индекс
- position: int, индекс (порядок в очереди)
- created_at: datetime, not null
- updated_at: datetime, not null

### Примечания по приватности и публикациям
- Поле `steps.user_idea_private` содержит приватные идеи пользователей и никогда не публикуется в группу.
- Публикуемый текст — `steps.public_text` — формируется ИИ по результатам обработки приватной идеи.
- Канон истории хранится в `stories.canon_summary` и должен обновляться после каждого публичного шага ИИ, не раскрывая будущие повороты.
