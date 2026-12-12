import asyncio
import io
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from config import BOT_TOKEN, EXAMPLES_DIR, setup_logging, validate_config
from services.openai_service import (
    generate_dialogue_summary,
    generate_product_card_data,
    generate_product_image_base64,
)
from services.pdf_service import build_dialogue_summary_pdf, build_product_card_pdf

logger = setup_logging()


class ReportStates(StatesGroup):
    waiting_for_dialogue = State()
    waiting_for_report_type = State()
    generating_report = State()


def get_report_type_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📋 Краткое содержание диалога (сроки, стоимость, требования)",
                    callback_data="report_type:summary",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🛍 Карточка товара (описание + генерация фото)",
                    callback_data="report_type:product",
                )
            ],
        ]
    )


def get_examples_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📄 Пример диалога: Заказ сайта (.txt)",
                    callback_data="example:website",
                ),
                InlineKeyboardButton(
                    text="☕ Пример диалога: Карточка товара (.txt)",
                    callback_data="example:product",
                ),
            ]
        ]
    )


dp = Dispatcher(storage=MemoryStorage())


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(ReportStates.waiting_for_dialogue)
    user_id = message.from_user.id if message.from_user else "unknown"
    logger.info("Пользователь %s запустил бота (/start)", user_id)

    welcome_text = (
        "👋 <b>Привет! Я бот-генератор PDF-отчетов по транскрибациям диалогов.</b>\n\n"
        "<b>Как со мной работать:</b>\n"
        "1️⃣ Отправьте мне транскрибацию диалога с клиентом <b>обычным текстовым сообщением</b> "
        "или прикрепите файл в формате <b>.txt</b>.\n"
        "2️⃣ Выберите кнопкой один из двух типов PDF-отчета:\n"
        "   • 📋 <b>Краткое содержание диалога</b> — резюме, выводы, сроки, стоимость и требования.\n"
        "   • 🛍 <b>Карточка товара</b> — структурированное описание товара, характеристики и AI-изображение товара.\n"
        "3️⃣ Получите готовый профессиональный PDF-файл в чате!\n\n"
        "💡 <i>Вы также можете протестировать бота на готовых тестовых диалогах по кнопкам ниже или командой /examples.</i>"
    )
    await message.answer(welcome_text, reply_markup=get_examples_keyboard())


@dp.message(Command("help"))
async def cmd_help(message: Message) -> None:
    help_text = (
        "ℹ️ <b>Справка по использованию бота:</b>\n\n"
        "• Отправьте текст диалога в чат или загрузите файл <code>.txt</code> (UTF-8 / CP1251).\n"
        "• После загрузки диалога появятся кнопки выбора типа отчета.\n"
        "• Команда /examples — получить файлы тестовых диалогов (заказ разработки сайта и карточка товара).\n"
        "• Команда /start — сбросить текущее состояние и начать заново."
    )
    await message.answer(help_text, reply_markup=get_examples_keyboard())


@dp.message(Command("examples"))
async def cmd_examples(message: Message) -> None:
    await message.answer(
        "📂 Выберите тестовый пример диалога (бот пришлет <code>.txt</code> файл и сразу загрузит его для генерации отчета):",
        reply_markup=get_examples_keyboard(),
    )


@dp.callback_query(F.data.startswith("example:"))
async def handle_example_callback(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    example_key = callback.data.split(":", 1)[1]
    user_id = callback.from_user.id if callback.from_user else "unknown"

    if example_key == "website":
        file_path = EXAMPLES_DIR / "website_order_dialogue.txt"
        title = "Тестовый диалог: Заказ создания корпоративного B2B-сайта"
    else:
        file_path = EXAMPLES_DIR / "product_card_dialogue.txt"
        title = "Тестовый диалог: Описание товара (портативная эспрессо-кофемашина)"

    if not file_path.exists():
        logger.error("Файл тестового примера не найден: %s", file_path)
        await callback.message.answer("❌ Файл примера не найден на сервере.")
        return

    dialogue_text = file_path.read_text(encoding="utf-8").strip()
    await state.update_data(dialogue_text=dialogue_text)
    await state.set_state(ReportStates.waiting_for_report_type)
    logger.info(
        "Пользователь %s загрузил тестовый пример '%s' (%d символов)",
        user_id,
        file_path.name,
        len(dialogue_text),
    )

    await callback.message.answer_document(
        document=FSInputFile(file_path),
        caption=(
            f"📎 <b>{title}</b>\n"
            f"Объем текста: <code>{len(dialogue_text)}</code> символов.\n\n"
            "Диалог уже загружен в память! Выберите тип PDF-отчета для генерации:"
        ),
        reply_markup=get_report_type_keyboard(),
    )


@dp.message(F.document)
async def handle_document_input(message: Message, state: FSMContext, bot: Bot) -> None:
    document = message.document
    user_id = message.from_user.id if message.from_user else "unknown"
    file_name = document.file_name or ""

    logger.info("Пользователь %s отправил файл: %s (%d байт)", user_id, file_name, document.file_size or 0)

    if not file_name.lower().endswith(".txt"):
        await message.answer(
            "⚠️ Пожалуйста, отправьте файл в текстовом формате <b>.txt</b> или пришлите текст диалога сообщением."
        )
        return

    if document.file_size and document.file_size > 2 * 1024 * 1024:
        await message.answer("⚠️ Файл слишком большой (максимум 2 МБ). Пожалуйста, отправьте файл меньшего размера.")
        return

    try:
        file_buffer = io.BytesIO()
        await bot.download(document, destination=file_buffer)
        raw_bytes = file_buffer.getvalue()

        try:
            dialogue_text = raw_bytes.decode("utf-8").strip()
        except UnicodeDecodeError:
            dialogue_text = raw_bytes.decode("cp1251", errors="replace").strip()

        if len(dialogue_text) < 20:
            await message.answer("⚠️ Файл пуст или содержит слишком мало текста для анализа (менее 20 символов).")
            return

        await state.update_data(dialogue_text=dialogue_text)
        await state.set_state(ReportStates.waiting_for_report_type)
        logger.info("Файл .txt от пользователя %s успешно прочитан (%d символов)", user_id, len(dialogue_text))

        await message.answer(
            f"✅ <b>Файл <code>{file_name}</code> успешно получен!</b>\n"
            f"Объем транскрибации: <code>{len(dialogue_text)}</code> символов.\n\n"
            "Выберите, какой тип PDF-отчета необходимо сформировать:",
            reply_markup=get_report_type_keyboard(),
        )
    except Exception as exc:
        logger.exception("Ошибка при чтении .txt файла от пользователя %s: %s", user_id, exc)
        await message.answer("❌ Произошла ошибка при чтении файла. Убедитесь, что это корректный текстовый файл .txt.")


@dp.message(F.text)
async def handle_text_input(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id if message.from_user else "unknown"
    dialogue_text = (message.text or "").strip()

    if len(dialogue_text) < 20:
        await message.answer(
            "⚠️ Текст слишком короткий для анализа. Пожалуйста, отправьте полную транскрибацию диалога "
            "(текстом или в файле <code>.txt</code>) либо выберите готовый пример через /examples."
        )
        return

    await state.update_data(dialogue_text=dialogue_text)
    await state.set_state(ReportStates.waiting_for_report_type)
    logger.info("Получена текстовая транскрибация от пользователя %s (%d символов)", user_id, len(dialogue_text))

    await message.answer(
        f"✅ <b>Транскрибация диалога принята!</b>\n"
        f"Объем текста: <code>{len(dialogue_text)}</code> символов.\n\n"
        "Выберите тип отчета, который нужно сгенерировать:",
        reply_markup=get_report_type_keyboard(),
    )


@dp.callback_query(F.data.startswith("report_type:"))
async def handle_report_generation(callback: CallbackQuery, state: FSMContext) -> None:
    user_id = callback.from_user.id if callback.from_user else "unknown"
    current_state = await state.get_state()

    if current_state == ReportStates.generating_report.state:
        await callback.answer("⏳ Генерация отчета уже выполняется, пожалуйста подождите...", show_alert=True)
        return

    state_data = await state.get_data()
    dialogue_text = state_data.get("dialogue_text")

    if not dialogue_text:
        await callback.answer("⚠️ Сначала отправьте текст диалога или файл .txt", show_alert=True)
        await callback.message.answer(
            "⚠️ Транскрибация диалога не найдена в сессии. Пожалуйста, отправьте текст диалога или файл <code>.txt</code>."
        )
        return

    await callback.answer()
    report_type = callback.data.split(":", 1)[1]
    await state.set_state(ReportStates.generating_report)

    status_msg = await callback.message.answer(
        "⏳ <b>Начинаю обработку диалога через OpenAI API...</b>\n"
        "Извлекаю структурированные данные в JSON..."
    )

    try:
        if report_type == "summary":
            logger.info("Старт генерации отчета 'Краткое содержание диалога' для пользователя %s", user_id)
            report_data = await generate_dialogue_summary(dialogue_text)

            await status_msg.edit_text(
                "📄 <b>Данные структурированы!</b>\n"
                "Формирую HTML по шаблону Jinja2 и компилирую PDF через WeasyPrint..."
            )

            pdf_path = await build_dialogue_summary_pdf(report=report_data, user_id=user_id)

            caption = (
                f"✅ <b>Готово! Аналитический отчет по диалогу сформирован.</b>\n\n"
                f"📌 <b>Тема:</b> {report_data.title}\n"
                f"⏱ <b>Сроки:</b> {report_data.deadlines_overview}\n"
                f"💰 <b>Стоимость:</b> {report_data.cost_overview}\n"
                f"📁 <b>Сохранено в:</b> <code>reports/{pdf_path.name}</code>"
            )

        elif report_type == "product":
            logger.info("Старт генерации отчета 'Карточка товара' для пользователя %s", user_id)
            product_data = await generate_product_card_data(dialogue_text)

            await status_msg.edit_text(
                f"🎨 <b>Описание карточки товара «{product_data.product_name}» готово!</b>\n"
                "Генерирую студийное изображение товара через OpenAI Image API..."
            )

            image_data_uri: str | None = None
            try:
                image_data_uri = await generate_product_image_base64(product_data.image_prompt)
            except Exception as img_exc:
                # Карточка товара остается полезной и без изображения: деградируем мягко.
                logger.warning(
                    "Не удалось сгенерировать изображение товара, PDF будет без фото: %s", img_exc
                )
                await callback.message.answer(
                    "⚠️ Не удалось сгенерировать изображение товара (OpenAI Image API). "
                    "Карточка будет сформирована без фотографии."
                )

            await status_msg.edit_text(
                "📄 <b>Изображение товара получено!</b>\n"
                "Подставляю данные в Jinja2-шаблон и генерирую PDF через WeasyPrint..."
            )

            pdf_path = await build_product_card_pdf(
                product=product_data,
                image_data_uri=image_data_uri,
                user_id=user_id,
            )

            caption = (
                f"✅ <b>Готово! Карточка товара сформирована.</b>\n\n"
                f"🛍 <b>Товар:</b> {product_data.product_name}\n"
                f"🏷 <b>Артикул:</b> <code>{product_data.sku_or_model}</code>\n"
                f"💰 <b>Цена:</b> {product_data.price}\n"
                f"📁 <b>Сохранено в:</b> <code>reports/{pdf_path.name}</code>"
            )
        else:
            raise ValueError(f"Неизвестный тип отчета: {report_type}")

        await callback.message.answer_document(
            document=FSInputFile(pdf_path),
            caption=caption,
            reply_markup=get_report_type_keyboard(),
        )
        await status_msg.delete()
        logger.info("PDF-отчет %s успешно отправлен пользователю %s", pdf_path.name, user_id)

    except Exception as exc:
        logger.exception("Ошибка при генерации отчета (%s) для пользователя %s: %s", report_type, user_id, exc)
        await status_msg.edit_text(
            f"❌ <b>Произошла ошибка при формировании отчета:</b>\n"
            f"<code>{type(exc).__name__}: {exc}</code>\n\n"
            "Пожалуйста, попробуйте еще раз или выберите другой тип отчета.",
            reply_markup=get_report_type_keyboard(),
        )
    finally:
        await state.set_state(ReportStates.waiting_for_report_type)


async def main() -> None:
    try:
        validate_config()
    except ValueError as err:
        logger.critical("Ошибка конфигурации: %s", err)
        raise

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    logger.info("Запуск Telegram-бота...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Бот остановлен.")
