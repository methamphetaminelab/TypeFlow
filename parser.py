"""
Простой парсер: читает файл .txt (одно слово на строку), фильтрует
и сохраняет валидные слова (только буквы, без спецсимволов/цифр/пробелов)
в файл .json, полностью перезаписывая его.

Запуск:
    python parser.py russian.txt words.json

Если кодировка входного файла неизвестна, скрипт попробует utf-8, cp1251 и utf-16.
"""
from __future__ import annotations
import sys
import json
import unicodedata
from pathlib import Path
from typing import Iterable, List


def read_lines_try_encodings(path: Path, encodings=("utf-8", "cp1251", "utf-16")) -> List[str]:
    last_err = None
    for enc in encodings:
        try:
            text = path.read_text(encoding=enc)
            return text.splitlines()
        except Exception as e:
            last_err = e
    raise last_err or RuntimeError("can't read file")


def normalize_word(raw: str) -> str | None:
    w = raw.strip()
    if not w:
        return None
    if w.startswith('\ufeff'):
        w = w.lstrip('\ufeff')
    w = unicodedata.normalize('NFKC', w)
    if w.isalpha():
        return w.lower()
    return None


def parse_words_from_lines(lines: Iterable[str]) -> List[str]:
    seen = set()
    out = []
    for raw in lines:
        nw = normalize_word(raw)
        if nw is None:
            continue
        if nw in seen:
            continue
        seen.add(nw)
        out.append(nw)
    return out


def write_json_words(words: List[str], out_path: Path) -> None:
    out_path.write_text(json.dumps(words, ensure_ascii=False, indent=2), encoding='utf-8')


def main(argv: list[str] | None = None) -> int:
    argv = list(argv) if argv is not None else list(sys.argv[1:])
    if len(argv) < 2:
        print("Usage: parse_russian_txt_to_json.py input.txt output.json")
        return 2

    in_path = Path(argv[0])
    out_path = Path(argv[1])

    if not in_path.exists():
        print(f"Input file not found: {in_path}")
        return 3

    print(f"Reading '{in_path}' ...")
    try:
        lines = read_lines_try_encodings(in_path)
    except Exception as e:
        print(f"Failed to read input file: {e}")
        return 4

    total_lines = len(lines)
    words = parse_words_from_lines(lines)
    written = len(words)

    words.sort()

    try:
        write_json_words(words, out_path)
    except Exception as e:
        print(f"Failed to write output file: {e}")
        return 5

    print(f"Done. Lines read: {total_lines}. Words written: {written}. Output: {out_path}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
