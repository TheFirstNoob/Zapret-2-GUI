"""list_health.py - здоровье списков: дубли, пересечения, покрытие доменов.

Универсальный слой для всех блоков, которые добавляют записи в списки
(probe, «Спорные домены», CDN-стабилизатор), и для фоновой проверки при
старте. Пользователь может править списки и в блокноте - поэтому проверка
идёт по файлам, а не по истории API.
"""
from __future__ import annotations

import os
import re
import threading
import time
from contextlib import contextmanager
from pathlib import Path

# include-домены: bundled (наши) + пользовательский.
# list-cdn-fix.txt сюда НЕ входит: его не подключает ни один пресет, поэтому
# он не является реальным обходом и не должен давать ложное «уже в обходе».
DOMAIN_INCLUDE_BUNDLED = ("list-general.txt", "list-google.txt",
                          "list-discord.txt")
DOMAIN_INCLUDE_USER = "list-include-user.txt"
# exclude-домены: исключение приоритетнее включения (проверяется первым)
DOMAIN_EXCLUDE_BUNDLED = ("list-exclude.txt",)
DOMAIN_EXCLUDE_USER = "list-exclude-user.txt"
# файлы, которые чистит dedupe (редактируются через GUI).
# Только user-файлы: lists/ipset-exclude.txt - СИСТЕМНЫЙ (приватные
# диапазоны), GUI/dedupe его не трогают (решение автора,
# исторический аудит §2.9); пользовательский - ipset-exclude-user.txt.
IPSET_INCLUDE_USER = "ipset-include-user.txt"
IPSET_EXCLUDE_USER = "ipset-exclude-user.txt"
USER_EDITABLE = (DOMAIN_INCLUDE_USER, DOMAIN_EXCLUDE_USER,
                 IPSET_INCLUDE_USER, IPSET_EXCLUDE_USER)

# Человекочитаемые названия для UI: пользователь должен видеть, где именно
# домен уже есть (системный список vs его собственный), а не только счётчик.
FILE_LABELS = {
    "list-general.txt": "системный: общие домены",
    "list-google.txt": "системный: Google",
    "list-discord.txt": "системный: Discord",
    "list-cdn-fix.txt": "системный: CDN-фиксы",
    "list-exclude.txt": "системный: исключения",
    "list-include-user.txt": "ваш: в обход",
    "list-exclude-user.txt": "ваш: не трогать",
    "ipset-include-user.txt": "ваш: IP в обход",
    "ipset-exclude-user.txt": "ваш: IP не трогать",
}


def file_label(name: str) -> str:
    """Название списка для пользователя (с пометкой системный/ваш)."""
    return FILE_LABELS.get(name, name)


def is_user_file(name: str) -> bool:
    """True для редактируемых пользователем списков."""
    return name in USER_EDITABLE or name in (
        DOMAIN_INCLUDE_USER, DOMAIN_EXCLUDE_USER)

_DOMAIN_RE = re.compile(r"^[a-z0-9]([a-z0-9._-]*[a-z0-9])?$")

# HTTP-сервер потоковый: две одновременные правки одного user-списка
# (например cdn/apply-all и клик по домену) делали read-modify-write
# одного и того же файла и теряли правку. Лок только на уровне модуля:
# движок (winws2) перечитывает файлы сам, гонок с ним тут нет.
_LIST_LOCK = threading.RLock()


@contextmanager
def list_lock():
    """Общий lock list-файлов: read-modify-write + sync combined-файла.

    RLock нужен, потому что API/синк могут держать транзакцию и вызывать
    save_user_list/add_domain/sync_include_list внутри неё."""
    with _LIST_LOCK:
        yield


def _entry(line: str) -> str:
    """Значимая часть строки: без комментария и пробелов, в нижнем регистре."""
    return line.split("#", 1)[0].strip().lower()


def read_entries(path: Path) -> list[str]:
    """Записи файла по порядку (без пустых строк и комментариев), с BOM-фиксом.

    Единственный парсер list-файлов (аудит 2026-10): срезает `#`-хвосты,
    приводит к нижнему регистру и вычищает невидимый мусор (BOM/zero-width
    из буфера обмена ломает матчинг домена)."""
    if not path.exists():
        return []
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    text = text.replace("\ufeff", "").replace("\u200b", "")
    return [e for e in (_entry(ln) for ln in text.splitlines()) if e]


def _files(root: Path) -> dict[str, list[str]]:
    names = DOMAIN_INCLUDE_BUNDLED + (DOMAIN_INCLUDE_USER,) \
        + DOMAIN_EXCLUDE_BUNDLED + (DOMAIN_EXCLUDE_USER,)
    return {n: read_entries(root / "lists" / n) for n in names}


def coverage(root: Path, domains: list[str]) -> dict[str, dict]:
    """Для каждого домена: где он уже есть - {includes: [файлы], excludes: [...]}."""
    files = _files(root)
    out: dict[str, dict] = {}
    for raw in domains:
        d = (raw or "").strip().lower().rstrip(".")
        if not d:
            continue
        out[d] = {
            "includes": [n for n in DOMAIN_INCLUDE_BUNDLED
                         + (DOMAIN_INCLUDE_USER,) if d in files[n]],
            "excludes": [n for n in DOMAIN_EXCLUDE_BUNDLED
                         + (DOMAIN_EXCLUDE_USER,) if d in files[n]],
        }
    return out


def check_health(root: Path) -> dict:
    """Дубли внутри файлов, повторы между include-файлами, конфликты
    «включение ↔ исключение» и лишние повторы в user-файлах."""
    files = _files(root)
    dups, cross, redundant, conflicts = [], [], [], []

    for name, entries in files.items():
        seen: dict[str, int] = {}
        for e in entries:
            seen[e] = seen.get(e, 0) + 1
        for e, count in seen.items():
            if count > 1:
                dups.append({"file": name, "entry": e, "count": count})

    bundled_inc = set()
    for n in DOMAIN_INCLUDE_BUNDLED:
        bundled_inc.update(files[n])
    bundled_exc = set()
    for n in DOMAIN_EXCLUDE_BUNDLED:
        bundled_exc.update(files[n])
    for e in sorted(bundled_inc & set(files[DOMAIN_INCLUDE_USER])):
        where_inc = [n for n in DOMAIN_INCLUDE_BUNDLED if e in files[n]]
        redundant.append({"file": DOMAIN_INCLUDE_USER, "entry": e,
                          "also_in": "стандартные списки",
                          "also_in_files": where_inc})
    for e in sorted(bundled_exc & set(files[DOMAIN_EXCLUDE_USER])):
        where_exc = [n for n in DOMAIN_EXCLUDE_BUNDLED if e in files[n]]
        redundant.append({"file": DOMAIN_EXCLUDE_USER, "entry": e,
                          "also_in": DOMAIN_EXCLUDE_BUNDLED[0],
                          "also_in_files": where_exc})

    inc_all: dict[str, list[str]] = {}
    for n in DOMAIN_INCLUDE_BUNDLED + (DOMAIN_INCLUDE_USER,):
        for e in files[n]:
            inc_all.setdefault(e, []).append(n)
    for e, where in inc_all.items():
        if len(where) > 1:
            cross.append({"entry": e, "files": where})

    exc_all = set()
    for n in DOMAIN_EXCLUDE_BUNDLED + (DOMAIN_EXCLUDE_USER,):
        exc_all.update(files[n])
    for e in sorted(set(inc_all) & exc_all):
        conflicts.append({
            "entry": e,
            "include": inc_all[e],
            "exclude": [n for n in DOMAIN_EXCLUDE_BUNDLED
                        + (DOMAIN_EXCLUDE_USER,) if e in files[n]],
        })

    # Пользователю показываем только то, что он может исправить: дубли/кросс/
    # конфликты с участием его файлов. Пересечения bundled-файлов - наша зона
    # (не должны вечно висеть у него предупреждением).
    dups_user = [d for d in dups if d["file"] in USER_EDITABLE]
    cross_user = [c for c in cross if any(n in USER_EDITABLE for n in c["files"])]
    conflicts_user = [c for c in conflicts
                      if any(n in USER_EDITABLE
                             for n in c["include"] + c["exclude"])]
    all_files = (DOMAIN_INCLUDE_BUNDLED + (DOMAIN_INCLUDE_USER,)
                 + DOMAIN_EXCLUDE_BUNDLED + (DOMAIN_EXCLUDE_USER,))
    return {"dups": dups, "cross": cross, "redundant": redundant,
            "conflicts": conflicts, "total_dups": len(dups_user),
            "total_cross": len(cross_user),
            "total_redundant": len(redundant),
            "total_conflicts": len(conflicts_user),
            "bundled_dups": len(dups) - len(dups_user),
            "bundled_cross": len(cross) - len(cross_user),
            "bundled_conflicts": len(conflicts) - len(conflicts_user),
            # Для UI: где системные списки, где пользовательские, и их подписи.
            "user_files": [DOMAIN_INCLUDE_USER, DOMAIN_EXCLUDE_USER],
            "system_files": list(DOMAIN_INCLUDE_BUNDLED + DOMAIN_EXCLUDE_BUNDLED),
            "file_labels": {n: file_label(n) for n in all_files}}


def dedupe(root: Path) -> dict:
    """Чистит редактируемые файлы: дубли внутри файла + записи, уже входящие
    в bundled-списки (для user-включений/исключений). Комментарии сохраняются."""
    with _LIST_LOCK:
        return _dedupe_unlocked(root)


def _dedupe_unlocked(root: Path) -> dict:
    files = _files(root)
    bundled_inc = set()
    for n in DOMAIN_INCLUDE_BUNDLED:
        bundled_inc.update(files[n])
    bundled_exc = set()
    for n in DOMAIN_EXCLUDE_BUNDLED:
        bundled_exc.update(files[n])
    drop_map = {
        DOMAIN_INCLUDE_USER: bundled_inc,
        DOMAIN_EXCLUDE_USER: bundled_exc,
        IPSET_INCLUDE_USER: set(),
        IPSET_EXCLUDE_USER: set(),
    }
    removed: dict[str, int] = {}
    for name, drop in drop_map.items():
        path = root / "lists" / name
        if not path.exists():
            continue
        try:
            lines = read_list_text(path).splitlines()
        except OSError:
            continue
        out, seen, n_removed = [], set(), 0
        for ln in lines:
            e = _entry(ln)
            if not e or ln.strip().startswith("#"):
                out.append(ln)
                continue
            if e in drop or e in seen:
                n_removed += 1
                continue
            seen.add(e)
            out.append(ln)
        if n_removed:
            _atomic_write(path, "\n".join(out) + ("\n" if out else ""))
            removed[name] = n_removed
    return {"removed": removed, "total": sum(removed.values())}


def _append_entry(path: Path, entry: str) -> None:
    """Добавляет запись в конец файла (создаёт файл и переводит строку).

    Запись атомарная: temp + os.replace в том же каталоге. Прежний
    write_text на месте обрезал user-список до нуля, если процесс умирал
    между чтением и записью (аварийное закрытие GUI) - а восстановить
    содержимое было нечем.
    """
    try:
        text = read_list_text(path) if path.exists() else ""
    except OSError:
        text = ""
    if text and not text.endswith("\n"):
        text += "\n"
    _atomic_write(path, text + entry + "\n")


def _remove_entry(path: Path, entry: str) -> bool:
    """Удаляет запись из файла (комментарии и порядок сохраняются)."""
    if not path.exists():
        return False
    try:
        lines = read_list_text(path).splitlines()
    except OSError:
        return False
    out, removed = [], False
    for ln in lines:
        e = _entry(ln)
        if e == entry and not ln.strip().startswith("#"):
            removed = True
            continue
        out.append(ln)
    if removed:
        _atomic_write(path, "\n".join(out) + ("\n" if out else ""))
    return removed


def _atomic_write(path: Path, text: str) -> None:
    """Записать файл целиком через temp + replace (как config/games).

    Не прерывает работу живого winws2 на середине: он перечитывает hostlist
    по mtime и увидит либо старый, либо новый файл, но не пустой. Имя
    временного файла уникально на поток и процесс - при параллельной
    записи (и при двух запущенных экземплярах) общий .tmp давал бы
    PermissionError на os.replace.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    last = None
    # Ретраи: файл, читаемый живым winws2/AV/индексатором, иногда занят на
    # мгновение - os.replace падает с OSError. Раньше это давало 500 из
    # сервисных API (переустановка службы). Ревью 23.10.
    for attempt in range(4):
        try:
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, path)
            return
        except OSError as e:
            last = e
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            if attempt < 3:
                time.sleep(0.15 * (attempt + 1))
    if last is not None:
        raise last


def atomic_write_text(path: Path, text: str) -> None:
    """Записать файл целиком через temp + replace (публичная обёртка).

    Нужна всем, кто пишет файлы, которые движок читает на живую: winws2
    перечитывает hostlist/ipset по mtime, а write_text на месте при обрыве
    процесса оставляет файл обрезанным до нуля - и обход молча теряет эту
    часть стратегии.
    """
    _atomic_write(Path(path), text)


def atomic_write_locked(path: Path, text: str) -> None:
    """atomic_write_text под _LIST_LOCK: для «чужих» авторов того же файла
    (например, тестер временно пишет ipset-include-user - аудит 2026-10)."""
    with _LIST_LOCK:
        _atomic_write(Path(path), text)


def read_list_text(path: Path) -> str:
    """Read a user list without destroying a non-UTF-8 (CP1251) foreground.

    Callers that rewrite a list (append/remove/dedupe) must not decode with
    errors="replace": that permanently replaces Cyrillic comments with U+FFFD.
    """
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return ""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            return raw.decode("cp1251")
        except UnicodeDecodeError:
            return raw.decode("utf-8-sig", errors="replace")


def append_lines(path: Path, lines: list[str]) -> None:
    """Атомарно дописать строки в конец файла (CDN-правки, «В обход» батчем).

    Раньше server писал сырым open("a") вне лока: гонка с сохранением
    списка из GUI теряла правку (аудит 2026-10)."""
    with _LIST_LOCK:
        try:
            text = read_list_text(path) if path.exists() else ""
        except OSError:
            text = ""
        if text and not text.endswith("\n"):
            text += "\n"
        _atomic_write(path, text + "\n".join(lines) + "\n")


def save_user_list(root: Path, filename: str, text: str) -> None:
    """Атомарная запись user-списка под _LIST_LOCK (редактор в GUI).

    Тот же лок, что у add_domain: иначе «Сохранить список» из вкладки Списки
    и добавление домена из «Спорных» перетирают друг друга - один пишет файл
    целиком, второй делает read-modify-write.
    """
    if filename not in USER_EDITABLE:
        raise ValueError(f"не user-список: {filename}")
    with _LIST_LOCK:
        _atomic_write(Path(root) / "lists" / filename, text)


def add_domain(root: Path, domain: str, mode: str = "include") -> dict:
    """Добавляет домен в user-список с дедупом и разбором конфликтов.

    result: added | already | moved | blocked | invalid.
    """
    with _LIST_LOCK:
        return _add_domain_locked(root, domain, mode)


def _add_domain_locked(root: Path, domain: str, mode: str) -> dict:
    d = (domain or "").strip().lower().rstrip(".")
    if not d or len(d) > 253 or ".." in d or not _DOMAIN_RE.match(d):
        return {"result": "invalid", "message": "Некорректный домен"}
    files = _files(root)
    inc_files = [n for n in DOMAIN_INCLUDE_BUNDLED + (DOMAIN_INCLUDE_USER,)
                 if d in files[n]]
    exc_files = [n for n in DOMAIN_EXCLUDE_BUNDLED + (DOMAIN_EXCLUDE_USER,)
                 if d in files[n]]

    if mode == "exclude":
        if exc_files:
            return {"result": "already", "files": exc_files,
                    "message": "Домен уже в исключениях"}
        with _LIST_LOCK:
            moved = _remove_entry(root / "lists" / DOMAIN_INCLUDE_USER, d)
            _append_entry(root / "lists" / DOMAIN_EXCLUDE_USER, d)
        return {"result": "moved" if moved else "added",
                "message": "Перенесён из обхода в исключения" if moved
                           else "Добавлен в исключения"}

    if inc_files:
        return {"result": "already", "files": inc_files,
                "message": "Домен уже в обходе"}
    blocked = [n for n in exc_files if n in DOMAIN_EXCLUDE_BUNDLED]
    if blocked:
        return {"result": "blocked", "files": blocked,
                "message": f"Домен в стандартных исключениях ({blocked[0]}) - "
                           "исключение сильнее, обход не сработает"}
    with _LIST_LOCK:
        moved = _remove_entry(root / "lists" / DOMAIN_EXCLUDE_USER, d)
        _append_entry(root / "lists" / DOMAIN_INCLUDE_USER, d)
    return {"result": "moved" if moved else "added",
            "message": "Перенесён из исключений в обход" if moved
                       else "Добавлен в обход"}


def remove_domain(root: Path, domain: str, mode: str = "include") -> bool:
    """Убирает домен из user-списка (включений/исключений); True если убрали."""
    d = (domain or "").strip().lower().rstrip(".")
    if not d:
        return False
    fname = DOMAIN_INCLUDE_USER if mode == "include" else DOMAIN_EXCLUDE_USER
    with _LIST_LOCK:
        return _remove_entry(root / "lists" / fname, d)
