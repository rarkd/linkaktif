import argparse
import collections
import concurrent.futures
import datetime
import json
import os
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

sys.dont_write_bytecode = True

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_TXT = os.path.join(BASE_DIR, "links.txt")
DEFAULT_CACHE = os.path.join(BASE_DIR, "ping_cache.json")

# Status HTTP yang menandakan server aktif/tersambung walau membatasi akses bot/auth
REACHABLE_HTTP_ERRORS = {401, 403, 405, 429}

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load_cache(cache_path):
    if not os.path.exists(cache_path):
        return {}
    try:
        with open(cache_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def safe_replace(src, dst, retries=5, delay=0.05):
    for attempt in range(retries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == retries - 1:
                raise
            time.sleep(delay)


def save_cache(cache_path, cache):
    tmp_path = cache_path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, ensure_ascii=False)
    safe_replace(tmp_path, cache_path)


def get_file_signature(path):
    try:
        st = os.stat(path)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def read_links(txt_path):
    if not os.path.exists(txt_path):
        return []
    links = []
    with open(txt_path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if line:
                links.append(line)
    return links


def normalize_url(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    # Encode path/query non-ASCII agar urllib tidak gagal
    path = urllib.parse.quote(parsed.path, safe="/:@&+$,;=-._~!*()'")
    query = urllib.parse.quote(parsed.query, safe="=&+/:?@$,;-._~!*()'")
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, path, query, parsed.fragment))


def check_url(url, timeout):
    target = normalize_url(url)
    if not target:
        return {
            "status": "dead",
            "http_code": None,
            "reason": "Format URL tidak valid",
            "checked_at": now_str(),
        }

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    ctx = ssl.create_default_context()

    req = urllib.request.Request(target, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            code = getattr(resp, "status", None) or resp.getcode()
            return {
                "status": "ok",
                "http_code": code,
                "reason": f"HTTP {code}",
                "checked_at": now_str(),
            }
    except urllib.error.HTTPError as err:
        if err.code in REACHABLE_HTTP_ERRORS:
            return {
                "status": "ok",
                "http_code": err.code,
                "reason": f"HTTP {err.code} (server aktif)",
                "checked_at": now_str(),
            }
        return {
            "status": "dead",
            "http_code": err.code,
            "reason": f"HTTP {err.code}",
            "checked_at": now_str(),
        }
    except urllib.error.URLError as err:
        return {
            "status": "dead",
            "http_code": None,
            "reason": str(err.reason),
            "checked_at": now_str(),
        }
    except Exception as err:
        return {
            "status": "dead",
            "http_code": None,
            "reason": str(err),
            "checked_at": now_str(),
        }


def deduplicate_links(links):
    seen = set()
    unique = []
    duplicates = []
    for u in links:
        if u in seen:
            duplicates.append(u)
        else:
            seen.add(u)
            unique.append(u)
    return unique, duplicates


def process_links(args, cache, cache_lock, force=False, quiet_if_no_work=False, prev_counts=None):
    links = read_links(args.txt)
    if not links:
        if not quiet_if_no_work:
            print(f"File kosong atau tidak ditemukan: {args.txt}", flush=True)
        return collections.Counter()

    curr_counts = collections.Counter(links)
    added_urls = []
    if prev_counts is not None:
        diff = curr_counts - prev_counts
        for u in dict.fromkeys(links):
            if diff[u] > 0:
                added_urls.append(u)

    unique_links, duplicate_urls = deduplicate_links(links)
    if duplicate_urls:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        for dup in duplicate_urls:
            print(f"[{ts}] [DUPLIKAT] Link duplikat dihapus -> {dup}", flush=True)

    to_check = []
    skipped_ok = 0
    cached_dead = set()

    for url in unique_links:
        entry = None if force else cache.get(url)
        if entry and entry.get("status") == "ok":
            skipped_ok += 1
        elif entry and entry.get("status") == "dead":
            cached_dead.add(url)
        else:
            to_check.append(url)

    if quiet_if_no_work and added_urls:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        dup_set = set(duplicate_urls)
        for url in added_urls:
            if url in dup_set:
                continue
            entry = cache.get(url)
            if entry and entry.get("status") == "ok":
                print(f"[{ts}] [CACHE] Sudah pernah di-ping (OK) -> {url}", flush=True)
            elif entry and entry.get("status") == "dead":
                print(f"[{ts}] [CACHE] Sudah tercatat mati (akan dihapus) -> {url}", flush=True)

    if quiet_if_no_work and not to_check and not cached_dead and not duplicate_urls:
        return curr_counts

    if not quiet_if_no_work:
        print(f"Total baris di txt : {len(links)}", flush=True)
        if duplicate_urls:
            print(f"Duplikat ditemukan : {len(duplicate_urls)} (akan dihapus)", flush=True)
        print(f"Sudah pernah ping  : {skipped_ok} (dilewati dari cache JSON)", flush=True)
        if cached_dead:
            print(f"Tercatat mati      : {len(cached_dead)} (akan dihapus)", flush=True)
        print(f"Link baru dicek    : {len(to_check)}", flush=True)
        print("-" * 50, flush=True)

    newly_dead = set()
    newly_ok = 0

    if to_check:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            future_map = {pool.submit(check_url, url, args.timeout): url for url in to_check}
            for future in concurrent.futures.as_completed(future_map):
                url = future_map[future]
                result = future.result()
                with cache_lock:
                    cache[url] = result
                    save_cache(args.cache, cache)

                ts = datetime.datetime.now().strftime("%H:%M:%S")
                if result["status"] == "ok":
                    newly_ok += 1
                    print(f"[{ts}] [OK]   {result['reason']} -> {url}", flush=True)
                else:
                    newly_dead.add(url)
                    print(f"[{ts}] [MATI] {result['reason']} -> {url}", flush=True)

    all_dead = cached_dead | newly_dead
    if all_dead or duplicate_urls:
        # Baca ulang links.txt agar link baru yang masuk saat proses berjalan tidak hilang
        latest_links = read_links(args.txt)
        deduped_latest, _ = deduplicate_links(latest_links)
        kept_links = [u for u in deduped_latest if u not in all_dead]
        dead_removed = sum(1 for u in deduped_latest if u in all_dead)
        dup_removed = len(latest_links) - len(deduped_latest)

        if len(kept_links) != len(latest_links):
            tmp_txt = args.txt + ".tmp"
            with open(tmp_txt, "w", encoding="utf-8") as f:
                for u in kept_links:
                    f.write(u + "\n")
            safe_replace(tmp_txt, args.txt)
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            if dead_removed > 0:
                print(f"[{ts}] Dihapus {dead_removed} link mati dari {args.txt}", flush=True)
            if dup_removed > 0:
                print(f"[{ts}] Dihapus {dup_removed} link duplikat dari {args.txt}", flush=True)
        curr_counts = collections.Counter(kept_links)
    else:
        dead_removed = 0
        dup_removed = 0

    if not quiet_if_no_work:
        print("-" * 50, flush=True)
        print(
            f"Ringkasan: Aktif baru={newly_ok}, Dilewati (cache)={skipped_ok}, Dihapus mati={dead_removed}, Dihapus duplikat={dup_removed}",
            flush=True,
        )
        print(f"Catatan JSON: {args.cache}", flush=True)

    return curr_counts


def main():
    parser = argparse.ArgumentParser(
        description="Cek koneksi link di links.txt secara real-time, hapus yang mati, dan catat riwayat di JSON."
    )
    parser.add_argument("--txt", default=DEFAULT_TXT, help="Path file links.txt")
    parser.add_argument("--cache", default=DEFAULT_CACHE, help="Path file JSON pencatat ping")
    parser.add_argument("--timeout", type=float, default=8.0, help="Timeout per link dalam detik (default: 8)")
    parser.add_argument("--workers", type=int, default=8, help="Jumlah pengecekan paralel (default: 8)")
    parser.add_argument("--interval", type=float, default=1.0, help="Interval pantau real-time dalam detik (default: 1)")
    parser.add_argument("--once", action="store_true", help="Jalankan sekali saja lalu keluar (tanpa mode real-time)")
    parser.add_argument("--force", action="store_true", help="Ping ulang semua link saat mulai meskipun sudah tercatat di JSON")
    args = parser.parse_args()

    cache = load_cache(args.cache)
    cache_lock = threading.Lock()
    last_cache_sig = get_file_signature(args.cache)

    last_txt_sig = get_file_signature(args.txt)
    prev_counts = process_links(args, cache, cache_lock, force=args.force, quiet_if_no_work=False)
    last_txt_sig = get_file_signature(args.txt) if last_txt_sig is None else last_txt_sig
    if get_file_signature(args.cache) != last_cache_sig:
        last_cache_sig = get_file_signature(args.cache)

    if args.once:
        return

    print("-" * 50, flush=True)
    print(f"Mode real-time aktif. Memantau: {args.txt}", flush=True)
    print("Tekan Ctrl+C untuk berhenti.", flush=True)

    try:
        while True:
            time.sleep(max(0.2, args.interval))

            cache_sig = get_file_signature(args.cache)
            cache_changed = cache_sig != last_cache_sig
            if cache_changed:
                cache = load_cache(args.cache)
                last_cache_sig = cache_sig

            txt_sig = get_file_signature(args.txt)
            if txt_sig != last_txt_sig or cache_changed:
                prev_counts = process_links(
                    args,
                    cache,
                    cache_lock,
                    force=False,
                    quiet_if_no_work=True,
                    prev_counts=prev_counts,
                )
                last_txt_sig = get_file_signature(args.txt)
                last_cache_sig = get_file_signature(args.cache)
    except KeyboardInterrupt:
        print("\nPemantauan real-time dihentikan.", flush=True)


if __name__ == "__main__":
    main()
