# Telegram-бот генерации PDF-отчетов по транскрибациям диалогов

Бот принимает транскрибацию диалога с клиентом (текстом или файлом `.txt`), с помощью
OpenAI API превращает её в структурированный JSON, подставляет данные в HTML-шаблон
Jinja2, генерирует PDF через WeasyPrint и отправляет готовый файл обратно в Telegram.

## Возможности

Бот умеет формировать два типа отчетов (выбор кнопкой после загрузки диалога):

| Тип отчета | Что внутри |
|---|---|
| 📋 **Краткое содержание диалога** | Резюме обсуждения, сроки (общие и по этапам), стоимость (общий бюджет и детализация), функциональные/технические и дизайн-требования, ключевые моменты, выводы, следующие шаги и риски |
| 🛍 **Карточка товара** | Название, категория, артикул, слоган, цена, наличие/доставка, краткое и подробное описание, преимущества, таблица характеристик, комплектация, целевая аудитория, гарантия + **AI-изображение товара** |

Дополнительно:

- приём текста сообщением или файла `.txt` (UTF-8 и CP1251, до 2 МБ);
- готовые тестовые диалоги по кнопкам в боте и командой `/examples`;
- строгий структурированный JSON от модели (Pydantic-схемы + Structured Outputs,
  с fallback на `json_object`);
- сохранение PDF в `reports/` и отправка в чат;
- обработка ошибок (файлы, API, генерация PDF) и логирование всех этапов в консоль и `logs/bot.log`.

## Структура проекта

```
.
├── bot.py                      # точка входа: aiogram, FSM, кнопки, обработчики
├── config.py                   # .env, пути, логирование, валидация конфига
├── models.py                   # Pydantic-схемы JSON-ответов модели
├── services/
│   ├── openai_service.py       # саммаризация, карточка товара, генерация изображения
│   └── pdf_service.py          # Jinja2 + WeasyPrint → PDF
├── templates/
│   ├── dialogue_summary.html   # шаблон отчета по диалогу
│   └── product_card.html       # шаблон карточки товара
├── examples/
│   ├── website_order_dialogue.txt   # тестовый диалог: заказ сайта
│   └── product_card_dialogue.txt    # тестовый диалог: карточка товара
├── reports/                    # готовые PDF (создается автоматически)
├── logs/                       # bot.log (создается автоматически)
├── smoke_test.py               # проверка шаблонов/PDF без OpenAI и Telegram
├── test_openai.py              # проверка реальных вызовов OpenAI API
└── requirements.txt
```

## Установка

Требуется Python 3.10+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Системные библиотеки для WeasyPrint

WeasyPrint использует Pango/Cairo/GObject.

**macOS (Homebrew):**

```bash
brew install pango cairo gdk-pixbuf libffi
```

`services/pdf_service.py` автоматически добавляет `/opt/homebrew/lib` и `/usr/local/lib`
в поиск библиотек, поэтому отдельные переменные окружения не нужны.

**Linux (Debian/Ubuntu):**

```bash
sudo apt install libpango-1.0-0 libpangoft2-1.0-0 libcairo2 libgdk-pixbuf-2.0-0
```

**Windows:** установите GTK3 Runtime и при необходимости задайте `WEASYPRINT_DLL_DIRECTORIES`.

## Настройка

Скопируйте `.env.example` в `.env` и заполните значения:

```ini
BOT_TOKEN=123456:ABC...
OPENAI_API_KEY=sk-...
OPENAI_TEXT_MODEL=gpt-4o-mini
OPENAI_IMAGE_MODEL=gpt-image-1
```

## Запуск

```bash
.venv/bin/python bot.py
```

Сценарий работы:

1. `/start` → бот ждет транскрибацию.
2. Отправьте текст диалога или файл `.txt` (или нажмите кнопку с примером).
3. Выберите тип отчета кнопкой.
4. Бот покажет статус этапов (JSON → изображение → PDF) и пришлет готовый PDF.

## Проверка без Telegram

```bash
# PDF-шаблоны на тестовых данных (OpenAI не вызывается)
.venv/bin/python smoke_test.py

# Реальные вызовы OpenAI: summary | product | image | product_pdf
.venv/bin/python test_openai.py summary
```

Результаты сохраняются в `reports/`, логи — в `logs/bot.log`.

## Как обеспечивается структурированный JSON

`services/openai_service.py`:

1. вызывает `client.beta.chat.completions.parse(...)` с `response_format=<Pydantic-модель>`;
2. при ошибке повторяет запрос в режиме `response_format={"type": "json_object"}`
   с JSON-схемой в системном промпте;
3. валидирует ответ через `model_validate_json`.

Схемы описаны в `models.py` (`DialogueSummaryReport`, `ProductCardReport`).

## Обработка ошибок и логирование

- проверка обязательных переменных `.env` при старте;
- ограничения на размер/тип файла и минимальную длину текста;
- fallback-декодирование `.txt` из CP1251;
- защита от повторного запуска генерации для одного пользователя;
- исключения OpenAI/WeasyPrint перехватываются, пользователь получает понятное сообщение,
  полный стектрейс пишется в `logs/bot.log`;
- логируются: старт бота, прием диалога, этапы OpenAI, генерация изображения,
  рендеринг шаблона, сохранение и отправка PDF.
