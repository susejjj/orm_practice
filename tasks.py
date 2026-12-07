import os
import sqlite3
import json
import time

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.db import connection
from library.models import Book, BookCopy, BookSelection

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.sqlite3")


def run_with_retry(func, max_attempts=5, delay=3):
    """ORM-запрос с переподключением при обрыве Neon."""
    for attempt in range(max_attempts):
        try:
            return func()
        except Exception as e:
            if attempt < max_attempts - 1:
                print(f"  ⚠ Попытка {attempt+1}/{max_attempts}: {type(e).__name__}")
                connection.close()
                time.sleep(delay)
            else:
                raise


def save_partial(task_no, data):
    """Сохраняет один результат в SQLite (дописывает/обновляет)."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "CREATE TABLE IF NOT EXISTS results "
        "(task_no INTEGER PRIMARY KEY, result_json TEXT NOT NULL)"
    )
    c.execute(
        "INSERT OR REPLACE INTO results VALUES (?, ?)",
        (task_no, json.dumps(data, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()


def main():
    # Создаём таблицу результатов
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS results "
        "(task_no INTEGER PRIMARY KEY, result_json TEXT NOT NULL)"
    )
    conn.close()

    # ===== Пункт 1. Фильтрация: книги Пушкина =====
    print("=== 1. Книги Пушкина (вариант 1) ===")
    pushkin = run_with_retry(
        lambda: list(Book.objects.filter(author='Пушкин').values('id', 'title'))
    )
    for b in pushkin:
        print(f"  ID={b['id']}, Название={b['title']}")
    save_partial(1, pushkin)
    print("  ✓ Сохранено в results.sqlite3")

    # ===== Пункт 2. Сортировка: 5 книг от А до Я =====
    print("\n=== 2. Пять книг от А до Я (вариант 3) ===")
    top5 = run_with_retry(
        lambda: list(
            Book.objects.order_by('title', 'id')[:5].values('id', 'title', 'author')
        )
    )
    for b in top5:
        print(f"  ID={b['id']}, Название={b['title']}, Автор={b['author']}")
    save_partial(2, top5)
    print("  ✓ Сохранено в results.sqlite3")

    # ===== Пункт 3. Связь таблиц: наличие рассказов =====
    print("\n=== 3. Наличие рассказов (вариант 3) ===")

    def get_stories():
        stories = []
        for book in Book.objects.filter(genre='рассказ').select_related('bookcopy'):
            avail = book.bookcopy.available_copies if book.bookcopy else 0
            stories.append({
                'id': book.id,
                'title': book.title,
                'available_copies': avail,
            })
            print(f"  ID={book.id}, Название={book.title}, Доступно={avail}")
        return stories

    stories = run_with_retry(get_stories)
    save_partial(3, stories)
    print("  ✓ Сохранено в results.sqlite3")

    # ===== Пункт 4. Подсчёт: книги с 1850 года =====
    print("\n=== 4. Книги с 1850 года (вариант 2) ===")
    cnt = run_with_retry(
        lambda: Book.objects.filter(publication_year__gte=1850).count()
    )
    print(f"  Количество: {cnt}")
    save_partial(4, {"count": cnt})
    print("  ✓ Сохранено в results.sqlite3")

    # ===== Пункт 5. Подборка: "Хочу прочитать" =====
    print("\n=== 5. Книги, которые хочется прочитать (вариант 3) ===")
    # Выберите 3 реальных ID из каталога
    chosen = [1, 15, 26]  # Руслан и Людмила, Анна Каренина, Бедная Лиза
    added = []
    for bid in chosen:
        try:
            BookSelection.objects.create(book_id=bid)
            print(f"  ✓ Добавлена ID={bid}")
            added.append(bid)
        except Exception as e:
            print(f"  ⚠ ID={bid}: {e}")
            added.append(bid)
    save_partial(5, added)
    print("  ✓ Сохранено в results.sqlite3")

    connection.close()
    print("\n✓ Соединение с Neon закрыто")

    # ===== Вывод итогового results.sqlite3 =====
    print("\n" + "=" * 60)
    print("Итог: results.sqlite3")
    print("=" * 60)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT task_no, result_json FROM results ORDER BY task_no")
    for row in c.fetchall():
        print(f"\nЗадание {row[0]}:")
        print(json.loads(row[1]))
    conn.close()
    print(f"\n✓ Файл: {DB_PATH}")


if __name__ == "__main__":
    main()