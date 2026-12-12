from typing import List
from pydantic import BaseModel, Field


class TimelineStage(BaseModel):
    stage: str = Field(..., description="Название этапа работ")
    duration: str = Field(..., description="Срок выполнения этапа")
    deliverables: str = Field(..., description="Результат этапа")


class CostItem(BaseModel):
    item: str = Field(..., description="Наименование статьи расходов или этапа")
    amount: str = Field(..., description="Стоимость (с указанием валюты)")
    note: str = Field(..., description="Примечание или условия")


class DialogueSummaryReport(BaseModel):
    title: str = Field(..., description="Заголовок отчета по диалогу")
    client_info: str = Field(..., description="Информация о клиенте / проекте / нише из диалога")
    short_summary: str = Field(..., description="Краткое содержание диалога (резюме обсуждения)")
    deadlines_overview: str = Field(..., description="Общие сроки проекта и ключевые дедлайны")
    timeline_stages: List[TimelineStage] = Field(
        default_factory=list,
        description="Разбивка сроков по этапам",
    )
    cost_overview: str = Field(..., description="Общая стоимость проекта и условия оплаты")
    cost_breakdown: List[CostItem] = Field(
        default_factory=list,
        description="Детализация стоимости по блокам/работам",
    )
    functional_requirements: List[str] = Field(
        default_factory=list,
        description="Функциональные и технические требования клиента",
    )
    design_and_content_requirements: List[str] = Field(
        default_factory=list,
        description="Требования к дизайну, контенту и интеграциям",
    )
    key_takeaways: List[str] = Field(
        default_factory=list,
        description="Основные ключевые моменты и договоренности",
    )
    conclusions_and_next_steps: List[str] = Field(
        default_factory=list,
        description="Выводы и следующие шаги по итогам диалога",
    )
    risks_or_open_questions: List[str] = Field(
        default_factory=list,
        description="Открытые вопросы или риски, требующие уточнения",
    )


class ProductSpec(BaseModel):
    name: str = Field(..., description="Название характеристики (например: Материал, Вес, Гарантия)")
    value: str = Field(..., description="Значение характеристики")


class ProductCardReport(BaseModel):
    product_name: str = Field(..., description="Полное коммерческое название товара")
    category: str = Field(..., description="Категория товара")
    sku_or_model: str = Field(..., description="Артикул или модель товара")
    tagline: str = Field(..., description="Короткий продающий слоган товара (УТП)")
    price: str = Field(..., description="Цена товара с валютой (и скидкой/условиями, если упомянуто)")
    availability_and_delivery: str = Field(
        ..., description="Наличие, сроки поставки или производства, комплектация"
    )
    short_description: str = Field(..., description="Краткое описание товара (1-2 абзаца)")
    detailed_description: str = Field(..., description="Подробное маркетинговое описание товара")
    key_features: List[str] = Field(
        default_factory=list,
        description="Ключевые преимущества и особенности товара",
    )
    specifications: List[ProductSpec] = Field(
        default_factory=list,
        description="Таблица технических характеристик товара",
    )
    target_audience: str = Field(..., description="Целевая аудитория и сценарии использования")
    package_contents: List[str] = Field(
        default_factory=list,
        description="Комплектация поставки",
    )
    warranty_and_care: str = Field(..., description="Гарантия и рекомендации по уходу/эксплуатации")
    image_prompt: str = Field(
        ...,
        description=(
            "Детальный промпт на английском языке для генерации реалистичного студийного "
            "продуктового фото данного товара на чистом светлом фоне (product photography, studio lighting)"
        ),
    )
