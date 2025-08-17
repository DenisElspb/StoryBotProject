# Пошаговая инструкция подключения Cursor AI к GitHub

## Шаг 1: Проверка Git
1. Откройте командную строку (cmd) или PowerShell
2. Выполните: `git --version`
3. Если Git не установлен, скачайте с https://git-scm.com/

## Шаг 2: Настройка Git
1. Установите имя пользователя: `git config --global user.name "Ваше имя"`
2. Установите email: `git config --global user.email "ваш@email.com"`
3. Отключите pager: `git config --global core.pager ""`

## Шаг 3: Создание SSH ключа
1. Сгенерируйте SSH ключ: `ssh-keygen -t ed25519 -C "ваш@email.com"`
2. Добавьте ключ в ssh-agent: `ssh-add ~/.ssh/id_ed25519`
3. Скопируйте публичный ключ: `cat ~/.ssh/id_ed25519.pub`

## Шаг 4: Добавление ключа в GitHub
1. Зайдите на https://github.com/settings/keys
2. Нажмите "New SSH key"
3. Вставьте скопированный ключ
4. Сохраните

## Шаг 5: Создание репозитория на GitHub
1. Зайдите на https://github.com
2. Нажмите "New repository"
3. Назовите репозиторий "StoryBotProject"
4. Не инициализируйте с README

## Шаг 6: Подключение локального репозитория
1. В папке проекта выполните:
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   git branch -M main
   git remote add origin git@github.com:DenisElspb/StoryBotProject.git
   git push -u origin main
   ```

## Шаг 7: Проверка подключения
1. Выполните: `ssh -T git@github.com`
2. Должно появиться: "Hi DenisElspb! You've successfully authenticated..."

## Альтернативный способ через HTTPS
Если SSH не работает, используйте HTTPS:
```bash
git remote add origin https://github.com/DenisElspb/StoryBotProject.git
```

## Проблемы и решения
- Если команды зависают: используйте `git config --global core.pager ""`
- Если нет доступа: проверьте SSH ключи или используйте HTTPS
- Если репозиторий не найден: создайте его на GitHub
