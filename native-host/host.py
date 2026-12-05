import json
import os
import struct
import sys

sys.dont_write_bytecode = True

if os.name == "nt":
    import msvcrt

    msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
    msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "links.txt")


def read_message():
    raw_length = sys.stdin.buffer.read(4)
    if not raw_length or len(raw_length) < 4:
        return None
    message_length = struct.unpack("<I", raw_length)[0]
    message_bytes = sys.stdin.buffer.read(message_length)
    if len(message_bytes) < message_length:
        return None
    return json.loads(message_bytes.decode("utf-8"))


def send_message(payload):
    encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(encoded)))
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()


def clean_text(value):
    if not value:
        return ""
    return " ".join(str(value).replace("\r", " ").replace("\n", " ").split())


def read_entries():
    if not os.path.exists(DB_PATH):
        return []
    entries = []
    with open(DB_PATH, "r", encoding="utf-8") as f:
        for idx, raw_line in enumerate(f, start=1):
            line = raw_line.rstrip("\r\n")
            if not line.strip():
                continue
            parts = line.split(" | ", 2)
            if len(parts) == 3:
                timestamp, url, title = parts
            elif len(parts) == 2:
                timestamp, url, title = parts[0], parts[1], ""
            else:
                timestamp, url, title = "", line, ""
            entries.append(
                {
                    "lineNumber": idx,
                    "raw": line,
                    "timestamp": timestamp,
                    "url": url,
                    "title": title,
                }
            )
    entries.reverse()
    return entries


def handle_save(msg):
    url = clean_text(msg.get("url"))
    if not url:
        return {"ok": False, "error": "URL kosong."}

    existing_urls = {entry["url"] for entry in read_entries()}
    if url in existing_urls:
        return {
            "ok": True,
            "duplicate": True,
            "dbPath": DB_PATH,
            "saved": {
                "url": url,
                "raw": url,
            },
        }

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    needs_newline = False
    if os.path.exists(DB_PATH) and os.path.getsize(DB_PATH) > 0:
        with open(DB_PATH, "rb") as rf:
            rf.seek(-1, os.SEEK_END)
            needs_newline = rf.read(1) != b"\n"

    with open(DB_PATH, "a", encoding="utf-8") as f:
        if needs_newline:
            f.write("\n")
        f.write(url + "\n")

    return {
        "ok": True,
        "dbPath": DB_PATH,
        "saved": {
            "url": url,
            "raw": url,
        },
    }


def handle_delete(msg):
    if not os.path.exists(DB_PATH):
        return {"ok": False, "error": "File links.txt tidak ditemukan."}

    target_line_num = msg.get("lineNumber")
    target_raw = msg.get("raw")

    with open(DB_PATH, "r", encoding="utf-8") as f:
        lines = f.readlines()

    new_lines = []
    deleted = False
    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.rstrip("\r\n")
        if (
            not deleted
            and target_line_num is not None
            and idx == int(target_line_num)
            and (target_raw is None or stripped == target_raw)
        ):
            deleted = True
            continue
        new_lines.append(raw_line)

    if not deleted and target_raw is not None:
        for raw_line in lines:
            if not deleted and raw_line.rstrip("\r\n") == target_raw:
                deleted = True
                continue
            new_lines.append(raw_line)

    if not deleted:
        return {"ok": False, "error": "Baris tidak ditemukan."}

    with open(DB_PATH, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

    return {"ok": True, "dbPath": DB_PATH}


def main():
    while True:
        msg = read_message()
        if msg is None:
            break

        action = msg.get("action")
        try:
            if action == "ping":
                entries = read_entries()
                send_message({"ok": True, "dbPath": DB_PATH, "count": len(entries)})
            elif action == "save":
                send_message(handle_save(msg))
            elif action == "list":
                entries = read_entries()
                send_message({"ok": True, "dbPath": DB_PATH, "links": entries})
            elif action == "delete":
                send_message(handle_delete(msg))
            else:
                send_message({"ok": False, "error": f"Aksi tidak dikenal: {action}"})
        except Exception as exc:
            send_message({"ok": False, "error": str(exc)})


if __name__ == "__main__":
    main()
