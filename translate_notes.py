import os
import time
import requests
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("YANDEX_API_KEY")
NOTES_DIR = Path(r"E:\system\config\Active Contents")
LANG_PAIR = "en-ru"

OUTPUT_DIR = Path("results")
BACKUP_DIR = Path("backups")

def search_books(query: str, directory: Path) -> list:
    """Searches for HTML files in the specified directory by a substring."""
    if not directory.exists():
        print(f"Error: Directory {directory} not found.")
        return []

    query = query.lower()
    matches = [f for f in directory.glob("*.html") if query in f.name.lower()]
    return matches


def fetch_translation(word: str) -> dict:
    """Calls the Yandex Dictionary API and returns parsed data."""
    url = "https://dictionary.yandex.net/api/v1/dicservice.json/lookup"
    params = {"key": API_KEY, "lang": LANG_PAIR, "text": word}

    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        if not data.get("def"):
            return None

        best_def = data["def"][0]
        best_tr = best_def["tr"][0]

        examples = []
        for ex in best_tr.get("ex", []):
            if "tr" in ex and ex["tr"]:
                examples.append((ex["text"], ex["tr"][0]["text"]))

        return {
            "word": word,
            "transcription": best_def.get("ts"),
            "translation": best_tr.get("text"),
            "examples": examples
        }
    except requests.RequestException as e:
        print(f"Network error while translating '{word}': {e}")
        return None


def format_csv_line(data: dict) -> str:
    """Formats data into the requested delimited string."""
    parts = [f'"{data["word"]}"']

    if data["transcription"]:
        parts.append(f'"{data["transcription"]}"')

    parts.append(f'"{data["translation"]}"')

    for ex_en, ex_ru in data["examples"]:
        parts.append(f'"{ex_en}"')
        parts.append(f'"{ex_ru}"')

    return ";".join(parts)


def backup_existing_file(filename: str):
    """Moves the existing file to the backup directory with a timestamp."""
    file_path = Path(filename)
    if file_path.exists():
        BACKUP_DIR.mkdir(exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        backup_name = f"{file_path.stem}_{timestamp}{file_path.suffix}"
        backup_path = BACKUP_DIR / backup_name

        file_path.rename(backup_path)
        print(f"Created backup: {backup_path}")


def process_book_notes(filepath: Path):
    """Parses the file, translates words, overwrites HTML, and saves results."""
    from bs4 import BeautifulSoup

    with open(filepath, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f, "html.parser")

    rows = soup.find_all("tr")
    if not rows:
        print("No note rows found in the file.")
        return

    translated_lines = []
    untranslated_lines = []
    nodes_to_remove = []

    print(f"\nFound {len(rows)} records. Starting processing...")

    for row in rows:
        div = row.find("div")
        if not div:
            continue

        text = div.get_text(strip=True)
        if not text:
            continue

        print(f"Processing: {text[:30]}...", end=" ", flush=True)

        translation_data = fetch_translation(text)

        if translation_data:
            line = format_csv_line(translation_data)
            translated_lines.append(line)
            nodes_to_remove.append(row)
            print("✓ Translated")
        else:
            untranslated_lines.append(text)
            print("✗ Not found in dictionary")

        #time.sleep(0.5)

    for node in nodes_to_remove:
        node.decompose()

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(str(soup))


    clean_book_name = "".join(c if c.isalnum() else "_" for c in filepath.stem)[:30]

    OUTPUT_DIR.mkdir(exist_ok=True)

    translated_file = OUTPUT_DIR / f"translated_{clean_book_name}.txt"
    untranslated_file = OUTPUT_DIR / f"untranslated_{clean_book_name}.txt"

    if translated_lines:
        backup_existing_file(translated_file)
        with open(translated_file, "w", encoding="utf-8") as f:
            f.write("\n".join(translated_lines) + "\n")

    if untranslated_lines:
        backup_existing_file(untranslated_file)
        with open(untranslated_file, "w", encoding="utf-8") as f:
            f.write("\n".join(untranslated_lines) + "\n")

    print(f"\nDone! Successful: {len(translated_lines)}, Failed/Skipped: {len(untranslated_lines)}.")
    print("The original book file has been updated.")


def main():
    if not API_KEY:
        print("Error: YANDEX_API_KEY is not set in the .env file.")
        return

    query = input("Enter a part of the book title to search: ").strip()
    matches = search_books(query, NOTES_DIR)

    if not matches:
        print("No books found.")
        return

    print("\nFound files:")
    for idx, match in enumerate(matches, 1):
        print(f"{idx}. {match.name}")

    try:
        choice = int(input("\nSelect the file number: ")) - 1
        if 0 <= choice < len(matches):
            selected_file = matches[choice]
            process_book_notes(selected_file)
        else:
            print("Invalid number.")
    except ValueError:
        print("Please enter a valid number.")


if __name__ == "__main__":
    main()