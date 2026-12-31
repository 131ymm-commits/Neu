"""Показать переписку прогона: peek.py ФАЙЛ.json.xz… — слова модели, команды и начало ответов."""
from __future__ import annotations

import json
import lzma
import sys
from pathlib import Path


def main() -> None:
    for name in sys.argv[1:]:
        path = Path(name)
        print("=====", path.parent.name, path.name)
        for message in json.loads(lzma.decompress(path.read_bytes()))["переписка"]:
            for part in message["content"] if isinstance(message["content"], list) else [{"type": "text", "text": str(message["content"])[:200]}]:
                kind = part.get("type")
                if kind == "text":
                    print(f"[{message['role']}]", part["text"][:1500])
                elif kind == "tool_use":
                    print("->", part["name"], json.dumps(part["input"], ensure_ascii=False)[:1500])
                elif kind == "tool_result":
                    print("<-", part["content"][:2500])


if __name__ == "__main__":
    main()
