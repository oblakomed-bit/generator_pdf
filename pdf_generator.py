#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Генератор PDF документов из HTML-шаблонов и CSV-данных
Использует WeasyPrint для генерации PDF и Jinja2 для рендеринга шаблонов
"""

import argparse
import csv
import logging
import os
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import List, Dict, Any

import pandas as pd
from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML, CSS

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('pdf_generator.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


def read_csv_data(csv_path: str, max_rows: int = None) -> pd.DataFrame:
    """
    Читает CSV файл с данными в DataFrame
    
    Args:
        csv_path: Путь к CSV файлу
        max_rows: Максимальное количество строк для обработки (None = все)
    
    Returns:
        DataFrame с данными из CSV
    
    Raises:
        FileNotFoundError: Если файл не найден
        ValueError: Если файл пустой или некорректный
    """
    if not os.path.exists(csv_path):
        logger.error(f"CSV файл не найден: {csv_path}")
        raise FileNotFoundError(f"CSV файл не найден: {csv_path}")
    
    try:
        # Читаем CSV с более гибкими параметрами для обработки запятых в полях
        # Используем Python парсер для более гибкой обработки проблемных CSV
        try:
            # Попытка использовать новый параметр on_bad_lines (pandas >= 1.3.0)
            df = pd.read_csv(
                csv_path,
                encoding='utf-8',
                quotechar='"',
                escapechar='\\',
                on_bad_lines='warn',
                engine='python'
            )
        except TypeError:
            # Для старых версий pandas используем error_bad_lines
            df = pd.read_csv(
                csv_path,
                encoding='utf-8',
                quotechar='"',
                escapechar='\\',
                error_bad_lines=False,
                warn_bad_lines=True,
                engine='python'
            )
        
        if df.empty:
            logger.error("CSV файл пустой")
            raise ValueError("CSV файл пустой")
        
        if max_rows and max_rows > 0:
            df = df.head(max_rows)
            logger.info(f"Обрабатывается {len(df)} строк из CSV")
        else:
            logger.info(f"Обрабатывается {len(df)} строк из CSV")
        
        return df
    
    except pd.errors.EmptyDataError:
        logger.error("CSV файл пустой или некорректный")
        raise ValueError("CSV файл пустой или некорректный")
    except Exception as e:
        logger.error(f"Ошибка при чтении CSV: {e}")
        raise


def render_template(template_path: str, data: pd.DataFrame, template_dir: str = None) -> str:
    """
    Рендерит HTML шаблон с данными через Jinja2
    
    Args:
        template_path: Путь к HTML шаблону
        data: DataFrame с данными
        template_dir: Директория с шаблонами (по умолчанию - директория шаблона)
    
    Returns:
        Рендеренный HTML в виде строки
    
    Raises:
        FileNotFoundError: Если шаблон не найден
    """
    if not os.path.exists(template_path):
        logger.error(f"Шаблон не найден: {template_path}")
        raise FileNotFoundError(f"Шаблон не найден: {template_path}")
    
    # Определяем директорию шаблонов
    if template_dir is None:
        template_dir = os.path.dirname(os.path.abspath(template_path))
        template_name = os.path.basename(template_path)
    else:
        template_name = os.path.basename(template_path)
    
    # Создаем окружение Jinja2 с поддержкой Unicode
    # В Jinja2 3.x конструкция 'with' встроена в язык, расширение не требуется
    env = Environment(
        loader=FileSystemLoader(template_dir),
        autoescape=select_autoescape(['html', 'xml'])
    )
    
    # Загружаем шаблон
    template = env.get_template(template_name)
    
    # Конвертируем DataFrame в список словарей для удобства работы в шаблоне
    data_list = data.to_dict('records')
    
    # Рендерим шаблон
    try:
        from datetime import datetime
        rendered_html = template.render(
            data=data_list,
            rows=data_list,
            df=data,
            current_date=datetime.now().strftime("%d.%m.%Y %H:%M")
        )
        logger.info("Шаблон успешно отрендерен")
        return rendered_html
    
    except Exception as e:
        logger.error(f"Ошибка при рендеринге шаблона: {e}")
        raise


def generate_pdf(html_content: str, output_path: str) -> None:
    """
    Генерирует PDF из HTML контента используя WeasyPrint
    
    Args:
        html_content: HTML контент в виде строки
        output_path: Путь для сохранения PDF файла
    
    Raises:
        Exception: При ошибках генерации PDF
    """
    try:
        # CSS для обработки длинных строк и кириллицы
        css = CSS(string='''
            @page {
                size: A4;
                margin: 1cm;
            }
            body {
                font-family: "DejaVu Sans", "Liberation Sans", Arial, sans-serif;
                font-size: 9pt;
                margin: 0;
                padding: 0;
            }
            h1 {
                margin: 10px 0;
                padding: 0;
            }
            table {
                width: 100%;
                border-collapse: collapse;
                margin: 10px 0;
                table-layout: fixed;
            }
            th, td {
                border: 1px solid #ddd;
                padding: 5px;
                text-align: left;
                word-wrap: break-word;
                overflow-wrap: break-word;
                word-break: break-word;
            }
            th {
                background-color: #4CAF50;
                color: white;
                font-weight: bold;
                font-size: 8pt;
            }
            td {
                font-size: 8pt;
            }
            td:nth-child(1) {
                width: 3%;
            }
            td:nth-child(2) {
                width: 12%;
            }
            td:nth-child(3) {
                width: 10%;
            }
            td:nth-child(4) {
                width: 10%;
            }
            td:nth-child(5) {
                width: 6%;
            }
            td:nth-child(6) {
                width: 10%;
            }
            td:nth-child(7) {
                width: 49%;
            }
            .description {
                word-wrap: break-word;
                overflow-wrap: break-word;
                word-break: break-word;
                white-space: normal;
            }
            .footer {
                margin: 10px 0;
                padding: 0;
            }
        ''')
        
        # Генерируем PDF
        HTML(string=html_content).write_pdf(output_path, stylesheets=[css])
        logger.info(f"PDF успешно создан: {output_path}")
    
    except Exception as e:
        logger.error(f"Ошибка при генерации PDF: {e}")
        raise


def open_pdf(pdf_path: str) -> None:
    """
    Автоматически открывает PDF файл в системном просмотрщике
    
    Args:
        pdf_path: Путь к PDF файлу
    """
    try:
        abs_path = os.path.abspath(pdf_path)
        
        # Определяем команду для открытия в зависимости от ОС
        if sys.platform == 'linux':
            subprocess.Popen(['xdg-open', abs_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif sys.platform == 'darwin':  # macOS
            subprocess.Popen(['open', abs_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif sys.platform == 'win32':  # Windows
            os.startfile(abs_path)
        else:
            # Fallback на webbrowser
            webbrowser.open(f'file://{abs_path}')
        
        logger.info(f"PDF открыт в просмотрщике: {abs_path}")
    
    except Exception as e:
        logger.warning(f"Не удалось открыть PDF автоматически: {e}")
        logger.info(f"PDF файл сохранен: {os.path.abspath(pdf_path)}")


def print_pdf(pdf_path: str) -> None:
    """
    Отправляет PDF на печать (Linux/офис)
    
    Args:
        pdf_path: Путь к PDF файлу
    """
    try:
        abs_path = os.path.abspath(pdf_path)
        
        if sys.platform == 'linux':
            # Используем lp для печати на Linux
            result = subprocess.call(['lp', abs_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if result == 0:
                logger.info(f"PDF отправлен на печать: {abs_path}")
            else:
                logger.warning("Не удалось отправить на печать. Убедитесь, что принтер настроен.")
        else:
            logger.warning("Автоматическая печать поддерживается только на Linux. Используйте системный просмотрщик.")
    
    except FileNotFoundError:
        logger.warning("Команда 'lp' не найдена. Установите CUPS для печати.")
    except Exception as e:
        logger.warning(f"Ошибка при отправке на печать: {e}")


def main():
    """Основная функция CLI"""
    parser = argparse.ArgumentParser(
        description='Генератор PDF документов из HTML-шаблонов и CSV-данных',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Примеры использования:
  python pdf_generator.py --csv orders.csv --template check.html --output чек.pdf
  python pdf_generator.py --csv orders.csv --template check.html --output чек.pdf --print
  python pdf_generator.py --csv orders.csv --template check.html --rows 10
        '''
    )
    
    parser.add_argument(
        '--csv',
        type=str,
        required=True,
        help='Путь к CSV файлу с данными (обязательный)'
    )
    
    parser.add_argument(
        '--template',
        type=str,
        default='template.html',
        help='Путь к HTML шаблону (по умолчанию: template.html)'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        default='document.pdf',
        help='Путь для сохранения PDF (по умолчанию: document.pdf)'
    )
    
    parser.add_argument(
        '--print',
        action='store_true',
        help='Отправить PDF на печать после генерации'
    )
    
    parser.add_argument(
        '--open',
        action='store_true',
        default=True,
        help='Автоматически открыть PDF после генерации (по умолчанию: True)'
    )
    
    parser.add_argument(
        '--no-open',
        dest='open',
        action='store_false',
        help='Не открывать PDF автоматически'
    )
    
    parser.add_argument(
        '--rows',
        type=int,
        default=None,
        help='Обработать только первые N строк CSV (по умолчанию: все)'
    )
    
    parser.add_argument(
        '--template-dir',
        type=str,
        default=None,
        help='Директория с шаблонами (по умолчанию: директория шаблона)'
    )
    
    args = parser.parse_args()
    
    try:
        # Читаем CSV данные
        logger.info(f"Чтение CSV файла: {args.csv}")
        df = read_csv_data(args.csv, max_rows=args.rows)
        
        # Рендерим шаблон
        logger.info(f"Рендеринг шаблона: {args.template}")
        html_content = render_template(args.template, df, template_dir=args.template_dir)
        
        # Генерируем PDF
        logger.info(f"Генерация PDF: {args.output}")
        generate_pdf(html_content, args.output)
        
        # Открываем PDF если нужно
        if args.open:
            open_pdf(args.output)
        
        # Печатаем если нужно
        if args.print:
            print_pdf(args.output)
        
        logger.info("✅ Генерация PDF завершена успешно!")
        print(f"\n✅ PDF успешно создан: {os.path.abspath(args.output)}")
        return 0
    
    except FileNotFoundError as e:
        logger.error(f"Файл не найден: {e}")
        print(f"\n❌ Ошибка: {e}", file=sys.stderr)
        return 1
    
    except ValueError as e:
        logger.error(f"Ошибка данных: {e}")
        print(f"\n❌ Ошибка: {e}", file=sys.stderr)
        return 1
    
    except Exception as e:
        logger.error(f"Неожиданная ошибка: {e}", exc_info=True)
        print(f"\n❌ Неожиданная ошибка: {e}", file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
