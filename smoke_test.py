"""
Локальный smoke-тест генерации PDF без Telegram и без обращения к OpenAI API.
Полезен для проверки шаблонов Jinja2 и установки WeasyPrint:

    .venv/bin/python smoke_test.py
"""
import asyncio
import logging
from pathlib import Path

from config import setup_logging
from models import (
    CostItem,
    DialogueSummaryReport,
    ProductCardReport,
    ProductSpec,
    TimelineStage,
)
from services.pdf_service import build_dialogue_summary_pdf, build_product_card_pdf

logger = setup_logging()


async def main() -> None:
    summary = DialogueSummaryReport(
        title="Разработка корпоративного B2B-сайта с каталогом и интеграцией 1С",
        client_info="ООО «НордСтройКомплект», оптово-розничные поставки инженерной сантехники",
        short_summary=(
            "Клиент нуждается в замене устаревшего сайта 2018 года на современный корпоративный "
            "портал с B2B-каталогом (8 500 SKU), личным кабинетом дилера и двусторонней "
            "интеграцией с «1С:Управление торговлей 11.5». Обсуждены сроки (10 недель), "
            "бюджет (900 000 руб.) и поэтапная схема оплаты 30/20/30/20."
        ),
        deadlines_overview="10 недель (2,5 месяца) до старта сезона в начале марта",
        timeline_stages=[
            TimelineStage(stage="Аналитика и проектирование", duration="2 недели", deliverables="ТЗ, схема БД, UX-прототипы"),
            TimelineStage(stage="UI-дизайн", duration="2 недели", deliverables="Дизайн-система в Figma, макеты десктоп/мобайл"),
            TimelineStage(stage="Разработка", duration="4 недели", deliverables="Frontend Next.js, Backend FastAPI, личный кабинет, поиск"),
            TimelineStage(stage="Интеграции и запуск", duration="2 недели", deliverables="1С, ЮKassa, СДЭК, SEO-редиректы, деплой в Docker"),
        ],
        cost_overview="900 000 рублей (без НДС, УСН), оплата 30/20/30/20 по этапам",
        cost_breakdown=[
            CostItem(item="Проектирование и UX/UI дизайн", amount="180 000 руб.", note="Аналитика, ТЗ, Figma"),
            CostItem(item="Каталог, поиск Elasticsearch и фронтенд", amount="280 000 руб.", note="Next.js SSR"),
            CostItem(item="B2B личный кабинет", amount="220 000 руб.", note="Заказ из Excel, счета PDF, DaData"),
            CostItem(item="Интеграции и SEO-миграция", amount="220 000 руб.", note="1С, ЮKassa, СДЭК, Docker"),
        ],
        functional_requirements=[
            "Каталог на 8 500 SKU с фильтрами по техническим характеристикам",
            "Двусторонняя интеграция с 1С:УТ 11.5 (CommerceML / REST API), обновление раз в 15 минут",
            "Личный кабинет B2B: регистрация по ИНН через DaData, индивидуальные цены, кредитный лимит",
            "Загрузка бланка заказа из Excel, скачивание счетов, актов и УПД в PDF",
            "Розничная корзина с оплатой картой и СБП через ЮKassa",
            "Расчет доставки через API СДЭК и Деловые Линии",
        ],
        design_and_content_requirements=[
            "Строгий индустриальный дизайн в фирменных цветах: тёмно-синий, графит, оранжевый акцент",
            "Копирайтинг и инфографика для главной, «О компании», «Условия сотрудничества», «Объекты»",
            "SEO: 301-редиректы, Schema.org, автогенерация мета-тегов, sitemap",
        ],
        key_takeaways=[
            "Технологический стек: Python FastAPI + PostgreSQL + Elasticsearch + Next.js",
            "2 месяца бесплатной гарантийной поддержки и обучение менеджеров",
            "Клиент передает тестовый контур 1С и контакт 1С-специалиста",
        ],
        conclusions_and_next_steps=[
            "Подготовить и отправить проект договора",
            "Получить тестовую базу 1С и реквизиты компании",
            "Согласовать дату старта проекта",
        ],
        risks_or_open_questions=[
            "Необходим доступ к тестовому контуру 1С до старта разработки",
            "Требуется уточнить регламент обновления остатков по трем складам",
        ],
    )

    product = ProductCardReport(
        product_name="Умная портативная эспрессо-кофемашина AERO Barista Pro X1",
        category="Портативные кофемашины",
        sku_or_model="ABP-X1-BLK",
        tagline="Настоящий барный эспрессо с густой пенкой крема — в офисе, в автомобиле и на вершине горы",
        price="14 990 ₽ (спеццена 12 990 ₽ при предзаказе с кейсом)",
        availability_and_delivery="В наличии на складе в Москве, отгрузка за 24 часа, доставка 1–3 дня",
        short_description=(
            "Портативная кофемашина с встроенным нагревателем и помпой 20 Бар. "
            "Готовит эспрессо из капсул Nespresso или свежемолотого кофе за 3 минуты."
        ),
        detailed_description=(
            "AERO Barista Pro X1 — флагманская портативная кофемашина с системой Hybrid Brewing 2-в-1. "
            "Керамический нагреватель доводит холодную воду до 92°C за 180 секунд, а аккумулятор "
            "7500 мАч обеспечивает до 5 порций на одном заряде. Корпус из анодированного алюминия "
            "с защитой IPX5 и OLED-дисплеем."
        ),
        key_features=[
            "Давление помпы 20 Бар — как у профессиональных кофемашин",
            "Система 2-в-1: капсулы Nespresso или молотый кофе",
            "Нагрев холодной воды до 92°C за 180 секунд",
            "Аккумулятор 7500 мАч, зарядка USB-C PD 30 Вт",
            "Влагозащита IPX5 и корпус из авиационного алюминия",
        ],
        specifications=[
            ProductSpec(name="Давление помпы", value="20 Бар"),
            ProductSpec(name="Температура заваривания", value="92°C ± 1°C"),
            ProductSpec(name="Объем резервуара", value="80 мл, нержавеющая сталь AISI 316"),
            ProductSpec(name="Автономность", value="до 5 порций с нагревом / до 150 порций с горячей водой"),
            ProductSpec(name="Вес и габариты", value="640 г, высота 208 мм, диаметр 72 мм"),
            ProductSpec(name="Материалы", value="Анодированный алюминий, Tritan (BPA-Free)"),
        ],
        target_audience="Автопутешественники, кемперы, бизнес-путешественники, офисные сотрудники, кофеманы",
        package_contents=[
            "Кофемашина AERO Barista Pro X1",
            "Адаптер для капсул Nespresso",
            "Фильтр-корзина для молотого кофе",
            "Термочашка 120 мл из Tritan",
            "Ложка-темпер, кисточка, кабель USB-C",
            "Дорожный кейс EVA, инструкция и гарантийный талон",
        ],
        warranty_and_care="24 месяца гарантии. Промывка адаптера после использования, раз в месяц цикл самоочистки.",
        image_prompt=(
            "A sleek matte black cylindrical portable espresso machine made of anodized aluminum "
            "with a thin bronze accent ring and a small OLED display showing 92°C, standing next to a "
            "transparent glass cup filled with rich espresso topped with golden crema, scattered coffee "
            "beans and one coffee capsule, clean bright studio background, soft commercial lighting"
        ),
    )

    summary_pdf = await build_dialogue_summary_pdf(summary, user_id="smoke")
    # Для smoke-теста изображение не генерируем (без API), шаблон должен корректно отрисовать заглушку
    product_pdf = await build_product_card_pdf(product, image_data_uri=None, user_id="smoke")

    for path in (summary_pdf, product_pdf):
        assert Path(path).exists() and Path(path).stat().st_size > 5000, f"PDF слишком мал: {path}"
        logger.info("OK: %s (%d байт)", path, Path(path).stat().st_size)


if __name__ == "__main__":
    logging.getLogger("weasyprint").setLevel(logging.ERROR)
    asyncio.run(main())
