"""args_transforms.py - постобработки токенов пресета (аудит #4).

Каждый шаг: (tokens, ctx) -> токены. Порядок КРИТИЧЕН и зафиксирован
PIPELINE (историческая последовательность build_args_from_preset; комментарии-
инварианты перенесены вместе с логикой). Публичный вход -
core.launcher.build_args_from_preset (сигнатуру не менять: её зовут
build_lite/build_portable и server._prepare_service_args).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import Optional

from core import games as games_store
from core.applog import log as _applog
from core.preset_parse import HIGH_PORTS
from core.youtube_watch_ranges import build_win_divert_raw_part

VOICE_PORTS = "19294-19344,50000-50100"


@dataclass(frozen=True)
class ArgsCtx:
    """Контекст шагов: пути, флаги и заранее резолвнутые пути файлов."""
    root_dir: Path
    lua_dir: Path
    blobs_dir: Path
    lists_dir: Path
    windivert_dir: Path
    game_filter_mode: str   # off|udp|tcp|both
    voice_mode: str         # off|fake|udplen
    debug: bool
    fake_blob: str
    autohostlist: bool
    ipset_catchall: bool
    discord_alt: bool
    auto_path: str          # "" если autohostlist выключен
    ipset_inc_path: str     # "" если файл пуст/отсутствует
    ipset_excl_path: str
    youtube_stall_watch: bool = False

    @property
    def lists_base(self) -> str:
        return str(self.lists_dir)


def _split_segments(tokens: list[str]) -> list[list[str]]:
    segs: list[list[str]] = [[]]
    for t in tokens:
        if t == "--new":
            segs.append([])
        else:
            segs[-1].append(t)
    return segs


def _arg_value(tokens: list[str], flag: str) -> str:
    for i, t in enumerate(tokens):
        if t == flag and i + 1 < len(tokens):
            return tokens[i + 1]
        if t.startswith(flag + "="):
            return t.split("=", 1)[1]
    return ""


def _is_voice_segment(seg: list[str]) -> bool:
    """Голосовой профиль - только по значению --filter-udp, не по пути."""
    return VOICE_PORTS in _arg_value(seg, "--filter-udp")


def _alt_tls_blob(ctx: ArgsCtx) -> Optional[Path]:
    if not isinstance(ctx.fake_blob, str) or not ctx.fake_blob:
        return None
    alt_file = ctx.blobs_dir / f"tls_clienthello_{ctx.fake_blob}.bin"
    if not alt_file.exists() and ctx.fake_blob.startswith("blob_"):
        alt_file = ctx.blobs_dir / f"tls_clienthello_{ctx.fake_blob[5:]}.bin"
    return alt_file if alt_file.exists() else None


def _blob_basename(token: str) -> str:
    name, sep, path = token.partition(":")
    return PureWindowsPath((path if sep else name).lstrip("@")).name


def _hostlist_basename(token: str) -> str:
    value = token.split("=", 1)[1] if "=" in token else ""
    return PureWindowsPath(value.lstrip("@")).name


def _append_wf_udp_ports(tokens: list[str], ports: str) -> None:
    """Дописать порты в --wf-udp-out (его значение - следующий токен)."""
    for i, t in enumerate(tokens):
        if (t == "--wf-udp-out" and i + 1 < len(tokens)
                and not tokens[i + 1].startswith("--")):
            cur = tokens[i + 1]
            have = cur.split(",")
            missing = [p for p in ports.split(",") if p and p not in have]
            if missing:
                tokens[i + 1] = cur + "," + ",".join(missing)


def transform_fake_blob(tokens: list[str], ctx: ArgsCtx) -> list[str]:
    """Fake blob selector: подмена TLS-фейка без записи в пресет.

    Регистрируется отдельное имя alt_tls на новый файл и переписывается
    параметр blob=<tls-blob> в ЛЮБОМ --lua-desync (fake, tls_fake_disorder,
    fakedsplit, ...) - seqovl_pattern (выравнивание перекрытия) и QUIC/HTTP
    блобы остаются родными (аудит T9 №5)."""
    alt_file = _alt_tls_blob(ctx)
    if alt_file is None:
        return tokens
    # имена --blob, чьи файлы - TLS clienthello (не quic/http)
    tls_blob_names = set()
    for i, t in enumerate(tokens):
        if (t == "--blob" and i + 1 < len(tokens)
                and _blob_basename(tokens[i + 1]).startswith("tls_clienthello_")):
            tls_blob_names.add(tokens[i + 1].split(":", 1)[0])
    tokens = list(tokens)
    tokens.insert(0, "--blob")
    tokens.insert(1, f"alt_tls:@{alt_file}")
    return [_swap_blob_ref(t, tls_blob_names) for t in tokens]


def _swap_blob_ref(t: str, tls_blob_names: set[str]) -> str:
    """Заменить параметр blob=<tls-блоб> на blob=alt_tls в ЛЮБОМ --lua-desync.

    Раньше подменялась только форма fake:blob=<blob>, поэтому custom-lua
    пресеты (fake-disorder: tls_fake_disorder:blob=..., fakedsplit:
    fakedsplit:blob=...) продолжали слать родной TLS-блоб и тумблер "fake
    blob" молча не работал (аудит T9 №5). Параметры функции (fakes/repeats/
    pos/...) сохраняются; seqovl_pattern= не трогаем - это позиция
    перекрытия, а не источник фейка; QUIC/HTTP-блобы не в tls_blob_names.
    """
    if not t.startswith("--lua-desync=") or "blob=" not in t:
        return t
    head, sep, params = t.partition("=")
    parts = params.split(":")
    changed = False
    for i, part in enumerate(parts):
        if part.startswith("blob=") and part[5:] in tls_blob_names:
            parts[i] = "blob=alt_tls"
            changed = True
    if not changed:
        return t
    return head + sep + ":".join(parts)


def transform_voice_udplen_rewrite(tokens: list[str], ctx: ArgsCtx) -> list[str]:
    """Discord Voice udplen: переписать инлайн голосовой блок.

    UDP-сегментации нет, DPI с жёсткой привязкой к длине/сигнатуре голосовых
    пакетов промахивается при сдвиге длины. Блок независим (сегментация
    --new) - переписывается на месте: без --payload/--out-range (медиа-поток
    непрерывный), udplen вместо fake."""
    if ctx.voice_mode != "udplen":
        return tokens
    rebuilt: list[str] = []
    for si, seg in enumerate(_split_segments(tokens)):
        if si > 0:
            rebuilt.append("--new")
        is_voice = _is_voice_segment(seg)
        i = 0
        while i < len(seg):
            t = seg[i]
            if is_voice:
                # Пары (option, value) удаляем вместе, не полагаясь на
                # конкретное значение: custom-пресет может иметь свой payload
                # или диапазон, и одиночный value стал бы orphan-токеном.
                if t == "--payload" or t == "--out-range":
                    i += 1
                    if i < len(seg) and not seg[i].startswith("--"):
                        i += 1
                    continue
                if t.startswith("--payload=") or t.startswith("--out-range="):
                    i += 1
                    continue
                if t in ("discord_ip_discovery", "-d10"):
                    i += 1
                    continue
                if t.startswith("--lua-desync=") and "fake:blob=quic_google" in t:
                    rebuilt.append("--lua-desync=udplen:increment=5:pattern=0xDEADBEEF")
                    i += 1
                    continue
            rebuilt.append(t)
            i += 1
    return rebuilt


def transform_merge_lua_init(tokens: list[str], ctx: ArgsCtx) -> list[str]:
    """CRITICAL (AGENTS.md §23): --lua-init @path отдельным аргументом с путём
    БЕЗ пробелов убивает парсинг winws2 - все опции после молча отбрасываются,
    остаётся 1 профиль no_action → десинка нет, результаты всех пресетов
    идентичны. Форма `=` работает с любым путём (плюс Cygwin-экспансия @file
    больше не задевает такой токен: слово начинается с `-`)."""
    merged: list[str] = []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t == "--lua-init" and i + 1 < len(tokens) and tokens[i + 1].startswith("@"):
            merged.append(t + "=" + tokens[i + 1])
            i += 2
        else:
            merged.append(t)
            i += 1
    return merged


def transform_user_lists(tokens: list[str], ctx: ArgsCtx) -> list[str]:
    """Юзер-списки инжектятся в КАЖДЫЙ блок с hostlist.

    winws2 (desync.c dp_match/dp_find) матчит hostlist ПО ПРОФИЛЮ и берёт
    ПЕРВЫЙ подходящий профиль; несколько --hostlist внутри профиля
    объединяются (hostlist.c AppendHostList). Добавление в конец затрагивало
    только последний (QUIC) блок - TCP-блоки юзерских доменов не видели.
    Инжект - перед первым hostlist-токеном. Ссылаемся на user-файлы
    ВСЕГДА (даже пустые): winws2 перечитывает hostlist/ipset на лету по mtime
    (проверено 2026-09-14), первая же правка применится без перезапуска.
    User + games домены - ОДИН union-файл и один --hostlist-токен вместо двух
    (2026-09-25): файлы-владельцы не смешиваются, args не растут от числа игр."""
    exclude_file = ctx.lists_dir / "list-exclude-user.txt"
    user_excl = f"--hostlist-exclude={exclude_file}" if exclude_file.exists() else ""
    include_file = ctx.lists_dir / "list-include-user.txt"
    include_path = games_store.sync_include_list(ctx.root_dir, include_file)
    user_inc = f"--hostlist={include_path}" if include_path is not None else ""
    if not (user_excl or user_inc):
        return tokens
    # winws2 ANDs --ipset с --hostlist внутри профиля (§24.2): инжект
    # SNI-include в ipset-сегмент схлопнул бы catch-all до доменов юзера.
    # hostlist-exclude безопасен в обоих случаях.
    out: list[str] = []
    for i, seg in enumerate(_split_segments(tokens)):
        if i > 0:
            out.append("--new")
        has_ipset = any(t.startswith("--ipset=") for t in seg)
        injected_once = False
        for t in seg:
            if not injected_once and (t.startswith("--hostlist=")
                                      or t.startswith("--hostlist-exclude=")):
                if user_excl:
                    out.append(user_excl)
                if user_inc and not has_ipset:
                    out.append(user_inc)
                injected_once = True
            out.append(t)
    return out


def transform_gamefilter_segments(tokens: list[str], ctx: ArgsCtx) -> list[str]:
    """GameFilter: захват высоких портов + catch-all профили."""
    tokens = list(tokens)
    if ctx.game_filter_mode in ("udp", "both"):
        # Не вставляем второй --wf-udp-out: по контракту winws2 он
        # перезаписывает предыдущий и срезает UDP 443/QUIC. %GameFilter%
        # уже добавляет HIGH_PORTS в глобальный флаг; здесь только
        # дополняем существующий список для пресетов без плейсхолдера.
        _append_wf_udp_ports(tokens, HIGH_PORTS)
    if ctx.game_filter_mode in ("tcp", "both"):
        tokens.append("--new")
        tokens.append(f"--filter-tcp={HIGH_PORTS}")
        tokens.append("--filter-l7=tls")
        tokens.append("--out-range")
        tokens.append("-d10")
        tokens.append("--payload")
        tokens.append("tls_client_hello")
        # Выбранный fake_blob должен применяться и здесь: сегмент добавляется
        # ПОСЛЕ подмены (transform_fake_blob), имя выбираем сами (аудит
        # 2026-10: alt_tls не доходил до игрового TLS).
        game_tls_blob = "google_tls"
        # alt_tls используем только если он реально объявлен предыдущим
        # шагом: повторный exists() здесь давал ссылку без --blob при гонке.
        if any(t == "--blob" and i + 1 < len(tokens)
               and tokens[i + 1].startswith("alt_tls:")
               for i, t in enumerate(tokens)):
            game_tls_blob = "alt_tls"
        tokens.append(f"--lua-desync=fake:blob={game_tls_blob}:repeats=6")
    if ctx.game_filter_mode in ("udp", "both"):
        tokens.append("--new")
        tokens.append(f"--filter-udp={HIGH_PORTS}")
        tokens.append("--out-range")
        tokens.append("-d10")
        # payload=all обязателен: lua fake по умолчанию не трогает unknown-UDP
        # (игровой трафик) - без него тоггл «Игровые порты» был холостым
        tokens.append("--lua-desync=fake:blob=quic_google:repeats=10:payload=all")
    return tokens


def transform_voice_segment(tokens: list[str], ctx: ArgsCtx) -> list[str]:
    """Discord Voice: фикс UDP (отдельный сегмент).

    Добавляем ТОЛЬКО пресетам без инлайн-голосового блока: у релизных он уже
    есть (fake - как есть, udplen - переписан трансформацией выше),
    добавление давало дубль профиля (аудит 2026-10: 9 сегментов вместо 8)."""
    tokens = list(tokens)
    has_inline_voice = any(_is_voice_segment(seg)
                           for seg in _split_segments(tokens))
    if ctx.voice_mode == "udplen" and not has_inline_voice:
        tokens.append("--new")
        tokens.append(f"--filter-udp={VOICE_PORTS}")
        tokens.append("--filter-l7=discord,stun")
        tokens.append("--lua-desync=udplen:increment=5:pattern=0xDEADBEEF")
    elif ctx.voice_mode == "fake" and not has_inline_voice:
        tokens.append("--new")
        tokens.append(f"--filter-udp={VOICE_PORTS}")
        tokens.append("--filter-l7=discord,stun")
        tokens.append("--payload=discord_ip_discovery")
        tokens.append("--out-range=-d10")
        tokens.append("--lua-desync=fake:blob=quic_google")
    return tokens


def transform_game_udp_pool(tokens: list[str], ctx: ArgsCtx) -> list[str]:
    """Игровые блокировки: UDP-фиксы (только старт соединения).

    Пул (2026-09-25): ОДИН --new-сегмент на группу правил с одинаковыми
    repeats/cutoff; порты - списком, CIDR всех правил группы - в общий
    pool-файл. fake с payload=all обязателен: lua не трогает unknown-UDP
    (игровой трафик) без явного аргумента."""
    tokens = list(tokens)
    game_rules = games_store.enabled_udp_rules(games_store.load_games(ctx.root_dir))
    if game_rules and ctx.game_filter_mode in ("udp", "both"):
        # GameFilter уже ловит HIGH_PORTS с payload=all: отдельные игровые
        # правила и дописывание портов избыточны.
        _applog("games", f"UDP-правила игр пропущены: GameFilter="
                         f"{ctx.game_filter_mode} покрывает порты "
                         f"({len(game_rules)} правил)")
    elif game_rules:
        if not any(t.startswith("quic_google:") for t in tokens):
            # Тот же блоб, что объявляют пресеты, но ПУТЬ АБСОЛЮТНЫЙ:
            # относительный резолвится движком от cwd, а служба стартует
            # winws2 с cwd=%SystemRoot%\System32 → «cannot access file
            # 'blobs/quic_initial_www_google_com.bin'» и обход не поднимается
            # вообще (исторический аудит §2.5).
            quic_blob = ctx.blobs_dir / "quic_initial_www_google_com.bin"
            if quic_blob.exists():
                tokens += ["--blob", f"quic_google:@{quic_blob}"]
            else:
                _applog("games", "UDP-пул: quic_google блоб не найден "
                                 f"({quic_blob}) - игровые сегменты пропущены")
                game_rules = []
        # Группируем и по наличию подсетей: правила без CIDR идут «широким»
        # пулом без --ipset (весь трафик на порту - для ручных правил игр).
        groups: dict[tuple[int, int, bool], list[dict]] = {}
        built = 0
        for rule in game_rules:
            wide = not rule["cidrs"]
            groups.setdefault((rule["cutoff"], rule["repeats"], wide),
                              []).append(rule)
        for (cutoff, repeats, wide), rules in groups.items():
            ports = ",".join(dict.fromkeys(str(r["ports"]) for r in rules))
            seg = ["--new", f"--filter-udp={ports}"]
            if not wide:
                cidrs = [c for r in rules for c in r["cidrs"]]
                key = f"d{cutoff}r{repeats}"
                try:
                    pool = games_store.write_cidr_pool_file(
                        ctx.root_dir, key, cidrs)
                except OSError as e:
                    # Не роняем установку службы 500-й: пропускаем группу,
                    # пишем причину в applog (ревью 23.10).
                    _applog("games", f"UDP-пул: не удалось записать pool "
                                     f"{key}: {e} - группа пропущена "
                                     f"(порты {ports})")
                    continue
                seg.append(f"--ipset={pool}")
            seg += ["--out-range", f"-d{cutoff}",
                    "--lua-desync=fake:blob=quic_google:"
                    f"repeats={repeats}:payload=all"]
            _append_wf_udp_ports(tokens, ports)
            tokens += seg
            built += 1
        _applog("games", f"UDP-пул: rules={len(game_rules)} "
                         f"pools={built} "
                         f"wide={sum(1 for k in groups if k[2])}")
    return tokens


def transform_ipset_include_dup(tokens: list[str], ctx: ArgsCtx) -> list[str]:
    """Юзерские IP-include, targeted-режим.

    winws2 ANDs --ipset с --hostlist внутри профиля, поэтому юзер-подсети не
    могут жить в общем блоке. Дублируем каждый блок с list-general и меняем
    SNI-hostlist на --ipset=<user file>: те же фильтры/payload/desync, но
    матчинг по IP назначения."""
    if not (ctx.ipset_inc_path and not ctx.ipset_catchall):
        return tokens
    out_segs: list[list[str]] = []
    for seg in _split_segments(tokens):
        out_segs.append(seg)
        if not any(t.startswith("--hostlist=")
                   and _hostlist_basename(t) == "list-general.txt" for t in seg):
            continue
        dup: list[str] = []
        for t in seg:
            if (t.startswith("--hostlist=")
                    and _hostlist_basename(t) == "list-general.txt"):
                dup.append(f"--ipset={ctx.ipset_inc_path}")
                dup.append(f"--ipset-exclude={ctx.lists_base}\\ipset-exclude.txt")
                if ctx.ipset_excl_path:
                    dup.append(f"--ipset-exclude={ctx.ipset_excl_path}")
            elif t.startswith("--hostlist=") or t.startswith("--hostlist-auto="):
                continue  # SNI-include бессмысленен в IP-дубле
            else:
                dup.append(t)
        out_segs.append(dup)
    return [x for i, s in enumerate(out_segs) for x in ([] if i == 0 else ["--new"]) + s]


def transform_discord_alt(tokens: list[str], ctx: ArgsCtx) -> list[str]:
    """ALT-режим Discord: вернуть :nodrop в lua-desync Discord-профилей.

    Профиль определяется по hostlist list-discord; voice-профиль не
    затрагивается. Для сетей, где drop-режим не бьёт холодный старт."""
    if not ctx.discord_alt:
        return tokens
    segs_alt = _split_segments(tokens)
    for seg in segs_alt:
        if _is_voice_segment(seg):
            continue
        if not any(t.startswith("--hostlist=")
                   and _hostlist_basename(t).startswith("list-discord")
                   for t in seg):
            continue
        for i, t in enumerate(seg):
            if t.startswith("--lua-desync=") and ":nodrop" not in t:
                seg[i] = t + ":nodrop"
    return [x for i, s in enumerate(segs_alt)
            for x in ([] if i == 0 else ["--new"]) + s]


def _yt_stall_profile(seg: list[str]) -> bool:
    """True for stock Google profiles (list-google) or the WS googlevideo segment."""
    for tok in seg:
        if tok.startswith("--hostlist="):
            if tok.split("=", 1)[1].replace("\\", "/").lower().endswith("list-google.txt"):
                return True
        if tok.startswith("--hostlist-domains="):
            if "googlevideo.com" in tok.lower():
                return True
    return False


def _yt_last_hostlist_idx(seg: list[str]) -> int:
    """Index of the last hostlist token. Observer goes after all hostlists."""
    end = -1
    i = 0
    while i < len(seg):
        tok = seg[i]
        if tok.startswith("--hostlist"):
            end = i
            if "=" not in tok and i + 1 < len(seg):
                end = i + 1
                i += 1
        i += 1
    return end


def _yt_state_at(seg: list[str], end: int, flag: str, default: str) -> str:
    val = default
    i = 0
    while i < end:
        tok = seg[i]
        if tok == flag and i + 1 < end:
            val = seg[i + 1]
            i += 2
            continue
        if tok.startswith(flag + "="):
            val = tok.split("=", 1)[1]
        i += 1
    return val


def transform_youtube_stall_watch(tokens: list[str], ctx: ArgsCtx) -> list[str]:
    """Add the opt-in YouTube stall observer and scoped inbound 443 capture.

    Only profiles matching list-google.txt (or hostlist-domains=googlevideo.com)
    get the Lua instance. The Lua script itself additionally limits records to
    YouTube domains. Inbound 443 capture is added through a WinDivert raw-part
    restricted to Google IPv4 ranges (and a few observed GGC prefixes), so
    unrelated sites/games are not captured.
    """
    if not ctx.youtube_stall_watch:
        return tokens
    segs = _split_segments(tokens)
    if not any(_yt_stall_profile(seg) for seg in segs):
        return tokens

    joined = " ".join(tokens)
    tag = "ws_off"
    if "wssize_fixer" in joined:
        tag = "ws_fixer"
    elif "wssize_compensate" in joined:
        tag = "ws_legacy"

    out_segs: list[list[str]] = []
    for seg in segs:
        if not _yt_stall_profile(seg):
            out_segs.append(seg)
            continue
        end = _yt_last_hostlist_idx(seg)
        if end < 0:
            end = 0
        after = end + 1
        in_range = _yt_state_at(seg, after, "--in-range", "x")
        out_range = _yt_state_at(seg, after, "--out-range", "a")
        payload = _yt_state_at(seg, after, "--payload", "all")
        ins = [
            "--in-range=a",
            "--out-range=a",
            "--payload=all",
            f"--lua-desync=stall_watch:tag={tag}",
            f"--in-range={in_range}",
            f"--out-range={out_range}",
            f"--payload={payload}",
        ]
        out_segs.append(seg[:after] + ins + seg[after:])

    filter_path = ctx.root_dir / "runtime" / "youtube_stall_watch.wf"
    filter_path.parent.mkdir(parents=True, exist_ok=True)
    filter_path.write_text(build_win_divert_raw_part() + "\n", encoding="utf-8")
    watch_dir = ctx.root_dir / "logs" / "youtube_stall_watch"
    watch_dir.mkdir(parents=True, exist_ok=True)

    globals_extra = [
        f"--lua-init=@{ctx.lua_dir / 'stall_watch.lua'}",
        f"--wf-raw-part=@{filter_path}",
        f"--writable={watch_dir}",
    ]
    flat = [x for i, s in enumerate(out_segs)
            for x in ([] if i == 0 else ["--new"]) + s]
    return globals_extra + flat


def transform_debug(tokens: list[str], ctx: ArgsCtx) -> list[str]:
    """Дописать --debug=@debug_winws2.log (файл создаём заранее)."""
    if not ctx.debug:
        return tokens
    debug_file = ctx.root_dir / "debug_winws2.log"
    if not debug_file.exists():
        # append, не write_text(""): другой запуск мог создать файл между
        # exists() и открытием - write_text обнулил бы уже записанные данные.
        with debug_file.open("a", encoding="utf-8"):
            pass
    return tokens + [f"--debug=@{debug_file}"]


# Порядок критичен (историческая последовательность build_args_from_preset):
# подмена блоба → переписывание voice-udplen → merge lua-init → инжект
# юзер-списков → GameFilter-сегменты → голосовой сегмент → игровой UDP-пул →
# дублирование ipset-include → discord-alt → debug.
PIPELINE = (
    transform_fake_blob,
    transform_voice_udplen_rewrite,
    transform_merge_lua_init,
    transform_user_lists,
    transform_gamefilter_segments,
    transform_voice_segment,
    transform_game_udp_pool,
    transform_ipset_include_dup,
    transform_discord_alt,
    transform_youtube_stall_watch,
    transform_debug,
)
