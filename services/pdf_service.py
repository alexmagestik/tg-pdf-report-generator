import asyncio
import ctypes.util
import logging
import os
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from config import REPORTS_DIR, TEMPLATES_DIR
from models import DialogueSummaryReport, ProductCardReport


def _patch_macos_homebrew_find_library() -> None:
    """
    На macOS (Apple Silicon / Intel) добавляет поддержку поиска системных библиотек
    Pango/Cairo/GObject из Homebrew (/opt/homebrew/lib и /usr/local/lib) для WeasyPrint.
    """
    orig_find_library = ctypes.util.find_library

    def custom_find_library(name: str):
        res = orig_find_library(name)
        if res:
            return res
        for prefix in ("/opt/homebrew/lib", "/usr/local/lib"):
            for candidate in (f"lib{name}.dylib", f"{name}.dylib", name):
                full_path = os.path.join(prefix, candidate)
                if os.path.exists(full_path):
                    return full_path
        return None

    ctypes.util.find_library = custom_find_library


_patch_macos_homebrew_find_library()

from weasyprint import HTML  # noqa: E402

logger = logging.getLogger(__name__)

jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)


def _render_html_to_pdf_sync(html_content: str, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html_content, base_url=str(TEMPLATES_DIR)).write_pdf(str(output_path))
    return output_path


async def build_dialogue_summary_pdf(
    report: DialogueSummaryReport,
    user_id: int | str = "user",
) -> Path:
    """
    Рендерит HTML-шаблон краткого содержания диалога через Jinja2
    и генерирует PDF-файл в папке reports/ через WeasyPrint.
    """
    timestamp_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    file_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"dialogue_summary_{user_id}_{file_ts}.pdf"
    output_path = REPORTS_DIR / filename

    logger.info("Рендеринг Jinja2 шаблона dialogue_summary.html")
    template = jinja_env.get_template("dialogue_summary.html")
    html_content = template.render(
        report=report,
        generated_at=timestamp_str,
    )

    logger.info("Генерация PDF через WeasyPrint: %s", output_path)
    await asyncio.to_thread(_render_html_to_pdf_sync, html_content, output_path)
    logger.info("PDF-отчет успешно сохранен: %s (%d байт)", output_path, output_path.stat().st_size)
    return output_path


async def build_product_card_pdf(
    product: ProductCardReport,
    image_data_uri: str | None,
    user_id: int | str = "user",
) -> Path:
    """
    Рендерит HTML-шаблон карточки товара через Jinja2 (включая сгенерированное изображение)
    и сохраняет итоговый PDF в папку reports/ через WeasyPrint.
    """
    timestamp_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    file_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"product_card_{user_id}_{file_ts}.pdf"
    output_path = REPORTS_DIR / filename

    logger.info("Рендеринг Jinja2 шаблона product_card.html")
    template = jinja_env.get_template("product_card.html")
    html_content = template.render(
        product=product,
        image_data_uri=image_data_uri,
        generated_at=timestamp_str,
    )

    logger.info("Генерация PDF карточки товара через WeasyPrint: %s", output_path)
    await asyncio.to_thread(_render_html_to_pdf_sync, html_content, output_path)
    logger.info("PDF карточки товара успешно сохранен: %s (%d байт)", output_path, output_path.stat().st_size)
    return output_path
