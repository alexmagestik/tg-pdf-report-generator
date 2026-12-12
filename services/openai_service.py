import base64
import json
import logging
from typing import Type, TypeVar
from urllib.request import urlopen

from openai import AsyncOpenAI
from pydantic import BaseModel

from config import OPENAI_API_KEY, OPENAI_IMAGE_MODEL, OPENAI_TEXT_MODEL
from models import DialogueSummaryReport, ProductCardReport

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

client = AsyncOpenAI(api_key=OPENAI_API_KEY)


async def _parse_structured_json(
    system_prompt: str,
    user_prompt: str,
    schema_model: Type[T],
) -> T:
    """
    Вызывает OpenAI API с гарантированным возвратом структурированного JSON
    по Pydantic-схеме (Structured Outputs / json_object fallback).
    """
    logger.info(
        "Отправка запроса в OpenAI Text API (модель: %s, схема: %s)",
        OPENAI_TEXT_MODEL,
        schema_model.__name__,
    )
    try:
        response = await client.beta.chat.completions.parse(
            model=OPENAI_TEXT_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            response_format=schema_model,
        )
        parsed = response.choices[0].message.parsed
        if parsed is not None:
            logger.info("Успешно получен и валидирован структурированный JSON (%s)", schema_model.__name__)
            return parsed
    except Exception as exc:
        logger.warning(
            "Structured Outputs (.parse) вернул ошибку (%s), пробуем режим json_object со схемой...",
            exc,
        )

    schema_json = json.dumps(schema_model.model_json_schema(), ensure_ascii=False, indent=2)
    fallback_system = (
        f"{system_prompt}\n\n"
        "ВАЖНО: Верни ответ СТРОГО в формате валидного JSON объекта, "
        "соответствующего следующей JSON Schema:\n"
        f"{schema_json}"
    )

    response = await client.chat.completions.create(
        model=OPENAI_TEXT_MODEL,
        messages=[
            {"role": "system", "content": fallback_system},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
    )
    raw_content = response.choices[0].message.content or "{}"
    logger.info("Получен JSON-ответ от модели, выполняем валидацию через Pydantic (%s)", schema_model.__name__)
    return schema_model.model_validate_json(raw_content)


async def generate_dialogue_summary(dialogue_text: str) -> DialogueSummaryReport:
    """
    Анализирует транскрибацию диалога и возвращает структурированный отчет:
    краткое содержание, сроки, стоимость, требования, ключевые моменты и выводы.
    """
    system_prompt = (
        "Ты — ведущий бизнес-аналитик и руководитель IT/коммерческих проектов. "
        "Проанализируй транскрибацию диалога с клиентом и подготовь подробный, "
        "структурированный аналитический отчет на русском языке. "
        "Обязательно выдели: краткое содержание диалога, сроки (общие и по этапам), "
        "стоимость (общий бюджет, этапы оплаты, детализацию по работам), "
        "функциональные/технические и дизайн-требования, ключевые моменты, "
        "выводы и дальнейшие шаги, а также открытые вопросы или риски. "
        "Если какие-то данные в диалоге не указаны явно, аккуратно отметь это на основе контекста. "
        "Заполняй все поля конкретикой из диалога; если данных действительно нет — кратко напиши "
        "«Не оговорено в диалоге» и укажи, что нужно уточнить. Не оставляй поля пустыми."
    )
    user_prompt = f"Транскрибация диалога:\n\n{dialogue_text}"

    return await _parse_structured_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema_model=DialogueSummaryReport,
    )


async def generate_product_card_data(dialogue_text: str) -> ProductCardReport:
    """
    Анализирует транскрибацию диалога и формирует структурированную карточку товара.
    """
    system_prompt = (
        "Ты — опытный продакт-маркетолог и специалист по e-commerce (маркетплейсы и каталоги). "
        "На основе транскрибации диалога извлеки всю информацию о товаре и сформируй "
        "профессиональную, продающую и технически точную карточку товара на русском языке. "
        "Заполни название, категорию, артикул/модель, слоган, цену, условия наличия и доставки, "
        "краткое и подробное описание, ключевые преимущества, полную таблицу характеристик, "
        "комплектацию, гарантию и рекомендации по уходу. "
        "В поле image_prompt напиши детальный промпт на английском языке для генерации "
        "реалистичной студийной фотографии этого товара (commercial studio product photography, "
        "clean background, high resolution, photorealistic, no text overlays). "
        "Заполняй все поля конкретикой из диалога; если данных нет — укажи «Не оговорено в диалоге»."
    )
    user_prompt = f"Транскрибация диалога с описанием товара:\n\n{dialogue_text}"

    return await _parse_structured_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema_model=ProductCardReport,
    )


async def generate_product_image_base64(image_prompt: str) -> str:
    """
    Генерирует изображение товара через OpenAI Images API (модель OPENAI_IMAGE_MODEL)
    и возвращает строку base64 (data URI: data:image/png;base64,...) для вставки в HTML/PDF.
    """
    logger.info(
        "Генерация изображения товара через OpenAI Images API (модель: %s). Промпт: %s",
        OPENAI_IMAGE_MODEL,
        image_prompt,
    )

    enhanced_prompt = (
        f"Professional commercial studio product photography: {image_prompt}. "
        "Clean studio lighting, sharp focus, minimalist neutral background, photorealistic, high quality, no text."
    )

    try:
        # Для моделей семейства gpt-image-* b64_json возвращается по умолчанию,
        # а параметр response_format может не поддерживаться в новых моделях.
        if OPENAI_IMAGE_MODEL.startswith("dall-e"):
            response = await client.images.generate(
                model=OPENAI_IMAGE_MODEL,
                prompt=enhanced_prompt,
                n=1,
                size="1024x1024",
                response_format="b64_json",
            )
        else:
            response = await client.images.generate(
                model=OPENAI_IMAGE_MODEL,
                prompt=enhanced_prompt,
                n=1,
                size="1024x1024",
            )

        image_data = response.data[0]
        if getattr(image_data, "b64_json", None):
            logger.info("Изображение товара успешно сгенерировано (получен b64_json)")
            return f"data:image/png;base64,{image_data.b64_json}"

        if getattr(image_data, "url", None):
            logger.info("Изображение товара получено по URL, загружаем в base64...")
            with urlopen(image_data.url, timeout=30) as resp:
                raw_bytes = resp.read()
            b64_str = base64.b64encode(raw_bytes).decode("ascii")
            return f"data:image/png;base64,{b64_str}"

        raise RuntimeError("OpenAI Images API не вернул ни b64_json, ни url")

    except Exception as exc:
        logger.error("Ошибка при генерации изображения моделью %s: %s", OPENAI_IMAGE_MODEL, exc)
        raise
