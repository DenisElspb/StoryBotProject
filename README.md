# 📚 StoryBot Project

Telegram-бот для создания коллективных историй с ИИ

## 🎯 Описание

Бот позволяет группе пользователей по очереди предлагать идеи для продолжения истории. На основе этих идей ИИ генерирует продолжение с учётом выбранного жанра и структуры.

## 🏗️ Статус разработки

🚧 **В разработке** - проект находится на стадии планирования и начальной настройки

## 📋 Основной функционал

- Групповая механика участия в Telegram
- Система очередей для участников
- Поддержка различных жанров (фэнтези, хоррор, романтика, детектив, sci-fi, комедия)
- Интеграция с ИИ (GPT, Claude, Mistral)
- Экспорт историй в различных форматах
- Система достижений и статистики

## 🛠️ Технологический стек

- **Язык:** Python 3.11+
- **Telegram Bot:** aiogram 3.x
- **База данных:** SQLite (разработка) / PostgreSQL (продакшен)
- **ИИ:** OpenAI GPT-4, Claude
- **ORM:** SQLAlchemy 2.x

## 📁 Структура проекта

```
StoryBotProject/
├── src/                 # Основной код
├── handlers/           # Обработчики команд бота
├── config/             # Конфигурационные файлы
├── data/               # База данных и данные
├── prompts/            # Шаблоны промптов для ИИ
├── docs/               # Документация
├── tests/              # Тесты
└── migrations/         # Миграции БД
```

## 🚀 Установка и запуск

### Предварительные требования

- Python 3.11+
- Git
- Telegram Bot Token

### Установка

```bash
# Клонирование репозитория
git clone https://github.com/ваш-username/StoryBotProject.git
cd StoryBotProject

# Создание виртуального окружения
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate     # Windows

# Установка зависимостей
pip install -r requirements.txt

# Настройка конфигурации
cp config/.env.example config/.env
# Отредактируйте config/.env с вашими токенами
```

## 📖 Документация

- [Техническое задание](docs/TZ.md)
- [План разработки](docs/development_plan.md)

## 🤝 Участие в разработке

Проект находится в активной разработке. Для участия:

1. Изучите [план разработки](docs/development_plan.md)
2. Выберите задачу из Issues
3. Создайте feature branch
4. Отправьте Pull Request

## 📄 Лицензия

MIT License - см. файл [LICENSE](LICENSE)

## 📞 Контакты

- GitHub Issues для багов и предложений
- Email: lihachevdv@bk.ru

---

⚡ **Powered by AI and Human Creativity** ⚡

