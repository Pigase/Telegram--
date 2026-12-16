import asyncio
import csv
from database import words_collection

async def import_words():
    count = 0
    with open("words_import.csv", mode="r", encoding="utf-8") as file:
        reader = csv.reader(file)
        for row in reader:
            if len(row) < 2:
                continue
            en = row[0].strip()
            ru = row[1].strip()
            
            # Проверяем, есть ли уже такое слово в базе (по английскому)
            existing = await words_collection.find_one({"en": en})
            if existing:
                # Если есть — обновляем перевод
                await words_collection.update_one({"_id": existing["_id"]}, {"$set": {"ru": ru}})
            else:
                await words_collection.insert_one({"en": en, "ru": ru})
                count += 1
    
    total = await words_collection.count_documents({})
    print(f"Импорт завершён! Добавлено новых слов: {count}")
    print(f"Всего слов в базе: {total}")

if __name__ == "__main__":
    asyncio.run(import_words())