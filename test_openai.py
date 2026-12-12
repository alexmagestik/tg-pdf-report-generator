"""
Проверка реальных вызовов OpenAI API (текстовая саммаризация + генерация изображения).
Запуск: .venv/bin/python test_openai.py [summary|product|image]
"""
import asyncio
import sys

from config import setup_logging
from services.openai_service import (
    generate_dialogue_summary,
    generate_product_card_data,
    generate_product_image_base64,
)

logger = setup_logging()


async def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "summary"

    if mode == "summary":
        dialogue = open("examples/website_order_dialogue.txt", encoding="utf-8").read()
        report = await generate_dialogue_summary(dialogue)
        print(report.model_dump_json(indent=2))
    elif mode == "product":
        dialogue = open("examples/product_card_dialogue.txt", encoding="utf-8").read()
        product = await generate_product_card_data(dialogue)
        print(product.model_dump_json(indent=2))
    elif mode in ("image", "product_pdf"):
        from services.pdf_service import build_product_card_pdf

        dialogue = open("examples/product_card_dialogue.txt", encoding="utf-8").read()
        product = await generate_product_card_data(dialogue)
        uri = await generate_product_image_base64(product.image_prompt)
        print(f"data_uri_length={len(uri)}")
        if mode == "product_pdf":
            path = await build_product_card_pdf(product, uri, user_id="e2e")
            print(f"PDF: {path}")
    else:
        raise SystemExit("unknown mode")


if __name__ == "__main__":
    asyncio.run(main())
