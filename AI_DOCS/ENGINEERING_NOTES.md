# Engineering notes — параметры, источники и история решений

> Собрано 2026-10-24 после чистки `0bd6626`, из удалённых
> `AI_DOCS/archive/*` и текущего кода. Это **справочник для будущих сессий**:
> где брать данные, какие параметры крутить, что уже проверено и что
> переоткрывать не нужно.
>
> Текущий код — авторитет. Даты у historical-фактов сохранены. Полные
> оригиналы удалённых документов остались в git-истории:
> `git -C <repo> show 0bd6626^:AI_DOCS/archive/<file>.md`.
>
> Внимание: в старых документах есть региональные/провайдерские/публичные
> IP и пользовательские кейсы. В git их заново не добавлять; чувствительные
> детали — только локально, вне репозитория.
>
> **2026-12-16:** актуальный движок — **1.0.9** (0.14 Pre-Release, ветка `exp/zapret2-1.0.9`); опубликован 0.13 на 1.0.8. Ниже — история, включая 1.0.8.

## 1. Источники и как обновлять

| Что | Источник | Как использовать |
|---|---|---|
| Движок winws2 | `github.com/bol-van/zapret2`; win-bundle `github.com/bol-van/zapret-win-bundle` | `bin/winws2.exe` **1.0.9** в 0.14 (0.13 — 1.0.8); обновлять движок и stock-lua вместе, `zapret-custom.lua` сохранять |
| WinDivert | `github.com/basil00/WinDivert` | `windivert/` + `bin/WinDivert*.dll/sys`; не чинить удалением при живом драйвере |
| Lua | `lua/zapret-lib.lua`, `zapret-antidpi.lua`, `zapret-auto.lua` — vendor; `zapret-custom.lua` — наш | vendor не рефакторить; обновлять только синхронизацией с upstream tag |
| IPset-база | V3nilla `github.com/V3nilla/IPSets-For-Bypass-in-Russia` → Flowseal `zapret-discord-youtube` / PR #19737 | 2026-12-16 по решению владельца база заменена на свежий Flowseal list (PR #19737 head `c3a9a95`): `lists/ipset-all.txt.gz` **34859 CIDR** (27201 v4 + 7658 v6), 116113 B, sha256 `d3468cc7…`; предыдущая 26441 CIDR — в git/`_analysis/pr19737/ipset-all-old.txt.gz`. A/B не проводился; ipset включается отдельно («Общий IP-обход»). История и риски — `IPSETS_V3NILLA.md` |
| Реестр РФ | `github.com/bol-van/rulist`: `reestr_hostname.txt`, `reestr_smart4`, `reestr_ipban4`; raw base `https://raw.githubusercontent.com/bol-van/rulist/main/` | один GET + фильтр по семействам; не массово в ipset |
| CDN-батарея | `github.com/hyperion-cs/dpi-checkers` (Apache-2.0), `ru/tcp-16-20/suite.v2.json` sha256 `9c844313…f50e7e`; snapshot 2026-11-14 = upstream HEAD `bb38d7a` | `CDN_HOSTS` в `core/tester_defs.py` (36 хостов, порядок upstream) + производные `list-cdn-test.txt` (12), `list-cdn-fix.txt` (9); обновлять только осознанной сверкой списка хостов, не вливать в ipset |
| ASN/DPI-пробы | `github.com/Runnin4ik/dpi-detector` (MIT; snapshot 2026-10-13: `tcp16.json` sha256 `546c14d6…`, `whitelist_sni.txt` sha256 `0f85b93e…`; upstream main на 2026-11-14 идентичен); `tcp16.json`/`whitelist_sni.txt` (upstream `domains.txt` не бандлим — рантаймом не читается, тест 4 «sweep SNI» = P2) | только диагностика; снимок обновлять `python tools/sync_dpi_detector.py --check/--apply` (jsDelivr → raw, sha256+дифф); атрибуция — `THIRD_PARTY_NOTICES.md` |
| Теория ТСПУ | `github.com/DanielLavrushin/tspu-docs` | локальный клон; SNI/деградация/двухстадийность |

> **Обновление движка 2026-11-26:** winws2 **1.0.8** (тег `93fbe9af81`,
> win-bundle `caf11b2d`; `winws2.exe` 657 920 B, SHA256 `9118b6b6…bed6`).
> WinDivert не менялся — наши `bin/WinDivert*` побайтно совпадают с бандлом.
> stock-lua 1.0.8: `zapret-lib.lua`, `zapret-antidpi.lua`, `zapret-auto.lua`,
> `zapret-obfs.lua` (pcap/tests без изменений); `lua_compat_ver` 6 — API
> совместим. Проверено: dry-run 11/11 пресетов, `check_arg_file`,
> pytest 381, api_smoke, security 47, живой запуск 1.0.8 (YouTube 204,
> Discord 200), медиа-проба 4.9/3.6 МБ @480p. Полезное из changelog:
> обрез порта в автолистах, `ip_len/ip6_len` при `frag_off`, ненулевая
> UDP-чексумма, предупреждение «профиль без фильтра» (следующие профили
> недостижимы).

> **Обновление движка 2026-12-16 (0.14 Pre-Release):** winws2 **1.0.9**
> (667 136 B, SHA256 `9f03a077…ed2d`, `7ed89108…`, `lua_compat_ver 6`);
> 6 stock Lua = official 1.0.9; `zapret-custom.lua` и `wssize-compensate.lua` сохранены.
> Новое: `wssize_fixer`, `--interpreter`, `-#` prefix, applist; `--wf-raw-filter`
> в 1.0.9 объединяется по AND (WS-сегмент больше не добавляет свой);
> `standard_success_detector` видит HTTP-ответ — в `auto` добавлен `http_reply`.
> Тесты: 589 + 47 security (16.12.2026). Детали — CHANGELOG (Pre-Release 0.14) и
> `_analysis/audit-2026-12-16/`.
>
**Flowseal #19241 «свои zapret2 Lua» (2026-11-30, информационно).**
Тред — площадка LLM-сгенерированных Lua (авторы прямо пишут «пишу с GPT»),
поэтому всё требует независимой проверки. Полезное к сведению:

- Вложение quic_gen.lua.txt («генератор блобов QUIC Initial») на проверку
  **неполное**: содержит сборку TLS ClientHello/QUIC-пакета, но в файле нет
  самой функции fake_quic_initial и регистрации блоба; обещанного
  «--blob не требуется» API динамических блобов в stock 1.0.8 не подтверждено.
  Плюс код пишет 32-байтный legacy_session_id и не заполняет
  transport_parameters — это не полноценный RFC 9001 Initial-клиент.
- Наш штатный quic_google — уже аутентифицированный QUIC v1 Initial 1200 B
  с SNI www.google.com и TP 0x0039; для нашего класса (измерено 0/20 → 20/20)
  генератор ничего нового не даёт. Идея «fake с точным доменом» — только в
  бэклог как гипотеза для сетей с доменным allowlist, не внедрять без A/B.
- Остальное в треде: adaptive_sni (LLM), chunked_payload_slow (автор: «требует
  доработки»), fake_ip_misdetection/stallbreak (статические аудиты LLM;
  файл stallbreak.txt вообще оказался fake_ip_misdirection) — мимо наших задач.

**Уточнение метрики QUIC-батареи (2026-11-30).** Успех = только
расшифрованный ServerHello с нашим CID. Retry, Version Negotiation и
нерасшифрованный Handshake — ответы сервера, но **не** подтверждение
прохождения Initial; раньше они давали ложный ok и могли завышать
сравнение плеч. Теперь quic_probe возвращает отдельные поля
server_hello/retry/vn/handshake, а батарея пишет их в лог; ok считается
строго по ServerHello.

> **0.13 cleanup (2026-11-30):** отдельная «QUIC-батарея» и сырой QUIC-клиент
> убраны из поставки (`core/quic_battery.py`, `core/quic_raw.py`, API
> `/api/youtube-quic-battery/*`, соответствующая UI-панель). Отчёт
> «Данные для поддержки» по-прежнему читает исторические
> `logs/quic_battery_*.json`, если они есть, но новых не создаёт. Сняты также
> HTTP-обёртки сравнения доставки и сканера узлов: `core/youtube_nodes.py`
> остаётся внутренней зависимостью отчёта.
| Механики обхода | `github.com/DanielLavrushin/b4` | RST/FIN/ACK, TTL, SNI-first; не переносить 1-в-1 |
| Референс Zapret 1 | `github.com/Flowseal/zapret-discord-youtube` | сравнение паттернов; чужие пресеты не вливать слепо |
| Обновления | `VERSION` в корне + raw GitHub / jsDelivr; Ed25519 release.json | не ослаблять fail-closed; зеркало jsDelivr — fallback |
| WebView2 | Evergreen WebView2 Runtime | preflight + browser fallback уже в `main.py` |
| WebView2 Runtime | `https://go.microsoft.com/fwlink/p/?LinkId=2124703` | ссылка в сообщении об ошибке |

Правила данных:
- `lists/list-general.txt` и остальные bundled-списки — курируемые, не
  автогенерируемые. User-файлы — `lists/*-user.txt`.
- `list-include-all.txt`, `list-games.txt`, `lists/games/_pool_*.txt` —
  генерируемые; вручную не редактировать.
- V3nilla/RKN — только источник кандидатов; широкий ipset лечит fix-класс,
  но ломает break-класс CDN (DO/Hetzner/OVH/Vultr/BuyVM). Решение по
  умолчанию: catchall выключен.
- ASN-скан — снимок, не приговор. Не сканить подряд и не делать вывод по
  одному прогону.
- ASN v2: скан сам глушит защиту и восстанавливает её service-aware;
  concurrency 8, `curl -S`, exit 28 различается по stderr (CONNECT/SYN DROP
  vs общий timeout), «не отвечает» подтверждается повтором. `example.com` —
  лучший белый SNI-зонд; чёрный SNI — контроль. Список `tcp16.json` протухает.
  Исторический ориентир: `example.com` 104/110, `hcaptcha.com` 84/110;
  одиночный прогон — снимок, не приговор; ASN-скан не влияет на стратегии.
  **2026-11-14 (аудит T16):** семантика приведена к dpi-detector — порт из
  пробы (6/110 HTTP), per-item `sni` (7 Fastly-проб FST-01..07), OK по факту
  полной отправки 32 КБ (не по HTTP-коду), DETECTED только при обрыве
  ≥12 КБ (<12 КБ = TIMEOUT/медленный канал, `TCP_BLOCK_MIN_KB=12`).
  Baseline 104/110 снят ДО правок — сравнивать с ним некорректно;
  live-прогон на RU-сети после мерджа не выполнялся.
  dpi-detector запускать обычным python: `python dpi_detector.py -t 34 --batch
  -o report.txt -c 30` (TUI/rich; не pythonw).
- Файлы данных: `lists/cdn-asn-probes.json` (110 ASN-проб),
  `lists/whitelist-sni.txt` (белые SNI), `lists/list-cdn-test.txt` (CDN-батарея),
  `lists/list-general.txt` / `list-google.txt` / `list-discord.txt` /
  `list-cdn-fix.txt` (кандидат; НЕ подключён к пресетам и не считается bundled), `lists/list-exclude*.txt` (исключения).

### Что известно о ТСПУ (tspu-docs)

- HTTPS блокируется по SNI; URL/путь внутри TLS не видны. HTTP — редирект
  на заглушку.
- `send RST off` — обычный режим: при блоке RST не приходит, соединение
  молча висит до таймаута (симптом `000`, не «сервер лёг»).
- Деградация вероятностная (capacity 0-100): отсюда «плавающие» 000 и
  чувствительность к объёму/повторам.
- DPI анализирует сессию/статистику, а не один пакет; повторяющиеся fake
  меняют доминирующий профиль. Повторы — тактический выигрыш, не гарантия.
- Двухстадийность: фильтр распознаёт → логи/списки обновляются → часть
  сессий может жить до обновления. Поэтому один замер = снимок.

### b4 (референс механик)

- SNI-first ClientHello — желательное правило; на проверенной сети не
  критично, но `make_blob.py` генерирует SNI-first.
- RST/FIN/ACK с испорченной TCP-суммой на проверенной сети не сработали
  (RST-off); оставить кандидатом для сетей, где RST реально шлётся.
- `dynamicTTL` соответствует нашей идее `ip_autottl=delta,min-max`;
  RST-protection в winws2/lua нет.

## 2. Параметры winws2 / Lua

### Запуск и аргументы

- Основной запуск и служба: `winws2 @"logs/run.conf"` /
  `@"logs/service_run.conf"` (длинные пути, cmd-лимит не мешает).
- В conf/argv обязательные значения могут идти отдельным токеном; опциональные
  требуют `--opt=value`. Для путей с пробелами/`@` используем attached form.
  **Никогда не начинать токен с `@`** (Cygwin раскроет как вложенный
  response-file). Исключение — осознанный `@conf` всего запуска.
- `--hostlist`, `--ipset`, `--hostlist-exclude`, `--ipset-exclude` — обычные
  пути; `--lua-init=@path` — `@` только в значении.
- `--hostlist-auto=<path>` — автолист (без `@`); `--autohostlist=@...` —
  неверная форма/старый флаг.
- `--new` разделяет профили. В профиле несколько `--hostlist` объединяются;
  побеждает первый профиль, у которого совпали фильтр и hostlist.
- `$file` на Windows не работает; Cygwin раскрывает только `@`, а `$`
  уходит в Linux-парсер и падает.
- `--wf-tcp-out` / `--wf-udp-out` — окно перехвата. `--filter-tcp` /
  `--filter-udp` + `--filter-l7` выбирают поток внутри окна.
- `--in-range`/`--out-range` — in-profile фильтры по счётчикам conntrack для
  последующих инстансов профиля. Формат `<mode>[N][(-|<)<mode>[N]]`
  (`-` включает верхнюю границу, `<` — нет), например `-d10`, `-s1`,
  `-n4`, `x`, `a`. Режимы: `a` always, `x` never, `n` номер пакета,
  `d` номер data-пакета, `b` байтовая позиция переданных данных,
  `s` относительный seq начала пакета, `p` относительный seq верхней
  границы (s+payload length). Дефолты winws2: `--in-range=x`,
  `--out-range=a`. `--out-range=-dN` — data-пакеты до N (`-d10` — типовой
  для игр/voice), `--in-range=-s1` — только первый входящий пакет.
- `--debug=@file` и `--debug=1` — рабочие режимы. Debug дорогой; для службы
  лучше файл. `--debug=1` не «ломает захват».
- `--wf-tcp-empty=0` — дефолт winws2: пустые ACK не перехватываются, это
  экономит ~50% CPU на скачивании, но ломает точность счётчика `n` (и любой
  логики, которой нужны ACK). Нужен `--wf-tcp-empty=1`, если используем
  `--out-range=-nN`/`--in-range=-nN` или zero-phase приёмы, которые смотрят
  ACK; цена — заметно больше пакетов в Lua/WinDivert.
- `--wf-udp-in=443` + hostlist-auto — только эксперимент для входящего QUIC,
  по умолчанию не включать.

### `--payload`

C-side `--payload` по умолчанию = `all` (upstream manual). Но Lua-функции
(`fake` и др.) без `:payload=` по умолчанию матчат только known-payload.
Для unknown UDP/игр поэтому **нужен `:payload=all` в конкретной lua-desync**;
это не глобальное требование для всех потоков.

| Поток | payload |
|---|---|
| TLS ClientHello | `tls_client_hello` |
| HTTP | `http_req` |
| QUIC | `quic_initial` |
| Discord voice discovery | `discord_ip_discovery` |
| unknown UDP / игры | `:payload=all` |

### Повторы, fake и split

- `repeats` — объём/доля фейков, не «красота» пакета. DPI классифицирует
  сессию по доминирующему SNI; исторический порог на проверенной сети:
  Discord ≥7-8, YouTube 6, General TCP 8, QUIC обычно без повторов.
- Не увеличивать repeats «на всякий случай»: растёт трафик и риск аномалии.
- `nodrop` отправляет оригинал; на SNI-блоках оригинал идёт за фейком и
  ломает цель. Discord-блоки переведены в drop-режим.
- `fake` обычно использует `tcp_ts=-1000`: сервер отбрасывает фейк по PAWS,
  DPI видит его раньше настоящего hello.
- `tcp_ts` на `multisplit` запрещён: сплит-части умирают по PAWS.
- `pos` в CLI — **zero-based**; движок конвертирует его в 1-based Lua-index
  (+1). `delete_pos_1` удаляет только offset 0, поэтому одиночный `pos=1`
  **валиден** и делает split. Текущие пресеты используют `pos=1,midsld`
  осознанно — это не обход no-op и не требует смены аргументов.
- `seqovl`/`seqovl_pattern` заполняют окно; `seqovl_pattern` берёт N байт
  от начала блоба, короткий блоб повторяется. Слишком большой блоб (>MSS)
  даёт лишний сегмент и падение доли фейков.
- `tls_mod=rnd,dupsid` — случайный вид + session id из реального hello;
  встроено в `default-alt` для Discord.
- `ip_id=zero`, `tcp_md5`, `rndsni`, `oob`, `repeater` — кандидаты;
  на проверенной сети повторяемость и объём важнее экзотики.
- Имя блоба должно быть Lua identifier: `[A-Za-z_][A-Za-z0-9_]*`.
  Цифровое имя (`2gis_tls`) — не silent skip, а стартовый reject
  `bad identifier '2gis_tls'` и exit 1. Алиасы в launcher остаются нужны.
- Блоб должен быть валидным ClientHello с SNI; JA3/шифры/GREASE на обход
  почти не влияют. SNI-first — желательное правило для других сетей; на
  проверенной сети не критично.
- **QUIC fake без `repeats`** структурно слабее TCP-fake: оригинальный QUIC
  Initial не дропается и уходит целым. `repeats` 6–11 для QUIC — кандидат из
  community-KB, но на проверенной сети работает и одиночный fake; менять
  только с A/B на нескольких сетях.
- `udplen`/`badsum`/`pktmod` на голосовых UDP-потоках исторически ломали
  обмен; применять только точечно и с откатом.

### Lua-файлы и аргументы

- Используются: `zapret-lib.lua`, `zapret-antidpi.lua`, `zapret-auto.lua`,
  `zapret-custom.lua`. Пресеты ссылаются через `--lua-init`.
- `zapret-obfs.lua` (wgobfs/ippxor) требует zapret на обоих концах и свой
  сервер — не наш сценарий.
- `zapret-pcap.lua` — dev-дамп: `--writable=<dir>` +
  `--lua-init=@lua/zapret-pcap.lua` + `--lua-desync=pcap:file=x.pcap`;
  полезен для разбора новых стратегий, в GUI не включать.
- `zapret-tests.lua` — самотесты lua при обновлении апстрима.
- `--blob name:@path` объявляет блоб; `blob=name` в lua ссылается на него;
  голый `--blob name` без спецификации — ошибка.
- Аргументы конфигурации: `--lua-gc`, `--comment` (в conf допустим),
  `--chdir` (кавычить путь с пробелами). Проверка — `validate_args` +
  `validate_lua` (`--intercept=0`).

### Тогглы

- **GameFilter**:
  - `off` — ничего;
  - `tcp` — `--filter-tcp=1024-65535 --filter-l7=tls` + fake, repeats 6;
  - `udp` — `--wf-udp-out=1024-65535`, `--filter-udp=1024-65535`,
    fake `quic_google` repeats 10, `payload=all`;
  - `both` — TCP+UDP.
  - Решение пользователя: `udp/both` имеет приоритет и **заменяет** game UDP
    rules; правила с портами <1024 при этом не применяются.
- **Discord Voice**: UDP `19294-19344,50000-50100`, `filter-l7=discord,stun`,
  `payload=discord_ip_discovery`, `out-range -d10`, fake/blobs; режим
  `udplen` — запасной (`increment=5:pattern=0xDEADBEEF`).
  Голосовой media часто `l7=unknown` — обычный voice-профиль его не матчит.
- **Auto hostlist**: `--hostlist-auto=<path>` в General/QUIC; файл
  `lists/zapret-auto.txt`. Работает только там, где есть hostname (QUIC);
  для UDP/игр/voice обычно неприменим.
- **ipset_catchall**: заменяет `--hostlist=list-general` на
  `--ipset=ipset-all.txt.gz` + `--ipset-exclude=ipset-exclude.txt`;
  include-hostlist удаляется (winws2 AND-ит ipset и hostlist). Dry-run при
  живом winws2 может дать «1 profile/already running» — это не поломка.
- **fake_blob**: меняет блоб fake, но не должен ломать payload/repeats.
- Изменение аргументов/тогглов требует restart/reinstall; правки списков
  применяются к новым подключениям без перезапуска (hot-reload по mtime).

### 2.10 zapret1 → zapret2: wssize и порядок профилей

- `--wssize 1:6` — синтаксис **zapret1 ENGINE**, не Flowseal: в их
  zapret1-батах 1.10.4 и pre-migration cdaf1b6^ — 0 вхождений
  wssize/udplen/template/import/ipcache/send (эти приёмы они начали
  использовать только после перехода на winws2):
  `window_size[:scale_factor]`, где `scale_factor` — **значение TCP
  window-scale option (сдвиг log2, 0..14), не множитель окна**. Проверено по
  zapret1: `nfq/darkmagic.c` пишет `tcpopt[t++]=scale_factor`, т.е. байт
  опции как есть. В winws2 это Lua-действие
  `--lua-desync=wssize:wsize=1:scale=6`; `wsize_rewrite`
  (zapret-lib.lua:1453-1475) ставит `tcp.th_win=wsize` и заменяет байт
  scale-опции, **увеличение scale блокируется** (только уменьшение).
  Типовые параметры upstream-мана 1.0.8: `wsize=1:scale=6`. Не «первые N пакетов».
- `wssize` — zero-phase, самоотключается на первом пакете с data
  (`forced_cutoff` может задать список payload'ов; `forced_cutoff=no` —
  не отключаться); с hostlist применим только при `--ipcache-hostname`.
  Порядок в профиле важен не сам по себе, а через in-profile фильтры
  (`--in-range`/`--out-range` действуют на ПОСЛЕДУЮЩИЕ инстансы): типовой
  паттерн Flowseal — `--in-range=-s1` → `wssize_compensate` →
  `--in-range=x` → `wssize:wsize=1:scale=N` (компенсатору нужен первый
  входящий SYN-ACK до отключения входящих). Wssize ставить до fake/multisplit,
  чтобы окно уже было изменено на том же пакете (иначе первый CH уйдёт со
  старым окном).
- Первый совпавший профиль выигрывает, но при появлении L7/hostname lookup может
  измениться: попадание домена в общий hostlist не гарантирует, что сработает
  выделенный профиль. Для googlevideo проверять фактические фильтры профиля.
- Не копировать zapret1-флаги в winws2 вслепую.

### 2.11 Эксперименты 2026-11-26 (GGC: TCP мёртв, QUIC жив)

- На проверенной сети TCP 443 до googlevideo (локальный GGC и зарубежные edge)
  не оживает ни от fake+multisplit, ни от выделенного профиля, ни от маппинга
  на зарубежный edge: TLS-хендшейк таймаутит, медиа-байт 0.
- **Ключевой замер:** один и тот же узел (178.66.83.78) мёртв по TCP/TLS, но
  отдаёт медиа по HTTP/3 (protocols={"h3":4}, remote_ip тот же, 1.2 МБ/15 с).
  То есть это блокировка транспорта TCP, а не сломанный узел кэша.
- QUIC fake бюджет (одиночные прогоны, НЕ вывод): baseline ≈ 5.25 МБ/25 с,
  repeats=4 ≈ 5.29 МБ/25 с, repeats=8 3.77 МБ (старт 671 мс). При разбросе
  ~50% (ниже) разница repeats=8 — в пределах шума, отдельного вывода нет.
- `--lua-desync=udplen:increment=4` после fake на QUIC Initial не сломал
  воспроизведение (один контрольный повтор 3.9 МБ/25 с, 480p); первый
  одиночный замер 0 байт был выбросом. Для утверждения нужен A/B с медианой.
- **Разброс между идентичными прогонами большой:** один и тот же baseline дал
  5.26 МБ и 3.83 МБ за 25 с (goodput 1.68 vs 1.22 Мбит/с). Одиночный прогон
  ничего не доказывает; для A/B нужны минимум 3 прогона и медиана.
- Синтаксис winws2, принятый dry-run 1.0.7/1.0.8 (и проходящий полные args
  `--intercept=0` на 1.0.8 при наличии stock lua):
  `--lua-desync=wssize:wsize=1:scale=10`;
  `tls_client_hello_clone:blob=session_tls:fallback=google_tls` +
  `fake:blob=session_tls:tls_mod=rnd,dupsid` + `multisplit:pos=1,midsld`.
- Вывод для этого класса сетей: рабочий путь — QUIC/h3; TCP-стратегии
  бессмысленны, пока транспорт режется.
- **A/B с медианой (по 3 прогона, 25 с, 480p):** baseline 3.89 МБ/1.25 Мбит/с,
  `repeats=4` 3.90 МБ/1.25, `fake+udplen` 4.03 МБ/1.29, повторный baseline
  3.92 МБ/1.26. Различий нет; все прогоны — 480p. Значит базовая QUIC-стратегия
  уже достаточна, а «улучшения» из сообщества на этой сети ничего не дают.
- Для замеров в CLI добавлен `--repeat N` (медиана + min/max по медиа-байтам).
- **Блобы и repeats на QUIC (2026-11-26, по 3 прогона, ВСЕ плечи с fake):**
  разницы по скорости между блобами нет; провалы без `repeats` (3 нуля
  подряд) **не воспроизвелись** при повторе — это был флак, а не эффект блоба.
  Разброс медиа-байт между идентичными прогонами 3.5–5.2 МБ (~50%), поэтому
  одиночный A/B ничего не решает, нужна медиана минимум из 3.
- **QUIC: fake ОБЯЗАТЕЛЕН на SNI-блоке (2026-11-29, raw-probe, 20 проб/плечо,
  служба остановлена на ручные conf):** native (без обхода) 0/20 ServerHello
  на GGC 178.66.83.78 с видео-SNI
  rr3---sn-gvnuxaxjvh-axqd.googlevideo.com; штатный conf `presets/default.txt`
  (один QUIC-профиль, `fake:blob=quic_google`, 1 fake, без repeats) —
  **20/20, медиана 804 мс**; fake repeats=6 — 20/20, 806 мс; Flowseal-like
  стэк (2 блоба 3+1, send ip_id=zero, udplen increment=32:min=1200:max=1300) —
  20/20, 805 мс; udplen alone — 20/20, 807 мс; send alone — 20/20, 809 мс.
  Контроль: тот же IP с SNI `www.google.com` проходит нативно → блок
  SNI-based на стадии QUIC Initial, и fake переводит его в pass. Старый вывод
  «fake не обязателен» **ОШИБОЧЕН** из-за конфаунда: «без-fake» конфиг убирал
  fake только из отдельного googlevideo-профиля, а generic QUIC-профили
  оставались с `fake:blob=quic_google`.
- **Метод (кандидат в tooling, в репо пока не добавлять):** raw QUIC Initial
  probe — `probe_net.quic_probe(ip, 443, sni)`, 20 проб/плечо, сравнение
  native vs current-conf на ОДНОМ IP/SNI; ловит SNI-based блок на стадии QUIC
  Initial без расходования видеотрафика и длинного A/B. После замеров служба
  возвращена в Running; ручные conf — scratch (`logs/A_base.conf` и т.п.).
- Предварительный вывод (не утверждение): на живом QUIC-пути скорость не
  зависит от блоба/повторов, но **сам fake может быть обязательным для
  прохождения** QUIC Initial (см. raw-probe выше); A/B добавок (repeats/
  udplen/send/2-й блоб) на этой сети ничего не даёт. Проверять силу
  блоба/повторов нужно там, где DPI реально режет.
- **Уточнение 2026-11-30 (после ревизии scratch-конфигов):** плечи
  `udplen alone` и `send alone` — это «baseline fake + добавка», а не работа
  без fake: в обоих сохранённых конфигах fake остался в обоих QUIC-профилях
  (`logs/D_udplen.conf`, `logs/E_send.conf`). Вывод «добавки не дают выигрыша»
  верен относительно baseline; standalone-режим не измерялся и не нужен, пока
  fake обязателен.
- **Блобы на рабочем TCP-обходе (2026-11-26):** взяли реальный service_run.conf
  и заменили ТОЛЬКО файл блоба `google_tls` (остальное байт-в-байт). 8 TLS-попыток
  к `youtube.com/generate_204` на каждый блоб: google 8/8 (0.18 с), 4pda 8/8
  (0.16), iana 8/8 (0.18), cloudflare 8/8 (0.19), steam 7/8 (0.20), max_ru 8/8
  (0.18), hcaptcha 8/8 (0.16). Разницы нет — блоб в 1.0.7 практически не влияет,
  когда сама конфигурация рабочая. 7/8 у steam — в пределах шума.
- Минимальный конфиг «только fake» или «fake+multisplit» для того же теста дал
  0/8 против 8/8 у полной службы: упрощённая конфигурация не воспроизводит
  рабочий обход. Для воспроизводимых A/B брать реальный conf и менять один
  параметр, а не собирать минимальный набор заново.
- **Repeats на TCP (2026-11-26):** в реальном conf менялся только `repeats` в
  Google-TLS-блоке: без repeats, 2, 4, 6, 8, 11 — во всех случаях 10/10 и
  медиана 0.16–0.18 с. На этом классе/таргете репиты не нужны; их ценность —
  страховка от вероятностного блока, которую нельзя измерить на стабильном
  таргете. Уменьшение репитов даёт экономию флуда без потери прохождения здесь.
- **Гигиена измерений (T7, 2026-11):** один и тот же конфиг даёт ~50% разброса
  медиа-байт между прогонами (3.5–5.2 МБ за 20–25 с). Поэтому: одиночный
  прогон ничего не доказывает — для A/B минимум 3 прогона и медиана;
  прерванный/упавший прогон = **INCONCLUSIVE** (не «0 байт» и не эффект);
  MDE (minimum detectable effect) не измерен — наблюдаемого разброса хватает
  лишь на грубое различие порядка 2×, меньшие эффекты требуют расчёта
  мощности и большего N; минимальный конфиг не воспроизводит службу — для
  A/B брать реальный conf и менять один параметр.

### 2.12 winws2 1.0.8: проверенные приёмы Flowseal post-migration (2026-11-29)

Контекст: Flowseal перешёл с zapret1 (winws.exe) на zapret2 (winws2.exe); их
свежие .bat (origin/main, 2026-11-27) используют template/import, send,
udplen min/max, новые pos-маркеры, tls_mod=...:sni=..., --wf-tcp-empty /
--ipcache-hostname, inline-hex блоб zero4 и собственные Lua-модули
(wssize-compensate/quic-upgrade/blobs). Проверено оффлайн на bin/winws2.exe
v1.0.8 (93fbe9af…): --dry-run + --intercept=0 на полных args, manual.en.md +
changes.txt upstream v1.0.8, stock-lua (хэши файлов lua/ равны upstream
v1.0.8). Захват не запускался.

Важно: это **НЕ новинки 1.0.8**. `send` (включая `delay`) есть уже в
zapret2 1.0 (в 1.0.5 stock-lua — точно); `--template` — с v0.4; свободный
`--import` — с v0.9.0; `ipcache-hostname` и DNS-кэш — к v0.8.2; `udplen`
`min`/`max` и маркеры (`midsld/endsld/sniext/extlen`) — в stock-lua 1.0.5.
Flowseal начал использовать эти приёмы только ПОСЛЕ миграции на winws2: в их
zapret1-батах 1.10.4 и pre-migration `cdaf1b6^` — 0 вхождений
wssize/udplen/template/import/ipcache/send. `wssize-compensate.lua` и
`quic-upgrade.lua` — их собственные файлы: upstream v1.0.8 `lua/` содержит
только stock `zapret-{lib,antidpi,auto,obfs,pcap,tests}.lua`.

- **Приёмка:** все 11 наших пресетов — dry-run rc=0; адаптированный
  Flowseal-style conf (2 шаблона + 8 профилей, 16 lua-инстансов) — dry-run
  rc=0 и --intercept=0 rc=0, т.е. резолвятся и custom-функции
  wssize_compensate, quic_upgrade, send, udplen, fake/multisplit/
  multidisorder. tools/args_golden.py compare — OK. Макс. WinDivert-фильтр
  наших пресетов на 1.0.8: 2026 B (auto), запас к лимиту 16K ≈ ×8.
- **--template/--import** (manual §Profile templates): шаблон — тоже профиль,
  но в рабочий список не входит; --import=<name> копирует настройки шаблона
  (list-параметры — hostlist/ipset/filter-* — добавляются к списку профиля;
  простые параметры, заданные после импорта, перекрывают импорт). Имя/номер
  шаблона не копируются; импорт только после объявления шаблона (иначе
  template '<name>' not found). Запрет: "autohostlist replacement is not
  supported" — шаблон с --hostlist-auto нельзя импортировать в профиль, где
  уже есть свой autohostlist. Одинаковый list-файл, пришедший через импорт,
  не даёт duplicate-ошибку; явный дубль того же файла в одном профиле
  по-прежнему фатален в 1.0.8 (проверено). Debug-лог показывает, как
  exclude-списки шаблонов попадают в активные профили.
- **send** (manual §send): отправляет КОПИЮ текущего dissect с модификациями
  (fooling/ip_id/ipfrag/reconstruct/rawsend) и отдаёт VERDICT_PASS — оригинал
  не отменяется. delay=<msec> — отложенная отправка через timer (очередь
  delayed-пакетов ограничена 64, 1.0.3+). repeats — из standard rawsend
  (идентичные повторы; ip_id не меняется, кроме ip_id=zero на Windows).
  dir=in|out|any: в текущем vendored Lua `send` вызывает direction-хелперы
  с дефолтом `any`, а не `out` (мануал заявляет out — проверять перед
  использованием). Проверено: send:repeats=1:dir=out:ip_id=zero — dry-run +
  intercept=0 rc=0.
- **udplen min/max** (manual §udplen): это ФИЛЬТРЫ, не клэмпы: min — не
  трогать пакеты с L4 payload меньше min; max — больше max; иначе increment
  (+ растянуть, − обрезать), pattern=<blob> (напр. zero4), pattern_offset;
  дефолт payload=known; при превышении MTU Windows молча не отправит
  (Linux — ошибка). --blob=zero4:0x00000000 = 4 нулевых байта (hex-блоб;
  нечётная длина -> invalid hex string; имя — Lua identifier, иначе
  bad identifier).
- **Позиции (markers)** manual §Markers: 1, -1, host, endhost, sld (старт
  second-level domain), endsld, midsld, sniext, extlen, method, ±N (sld+3,
  midsld-1, endhost-1). Проверено на реальном CH: все маркеры из набора
  host,endhost,sld,endsld,midsld,sld+3,endhost-1,midsld-1,1,-10,sniext,
  sniext+1,extlen резолвятся; неизвестный маркер даёт runtime-ошибку
  "bad marker list" (dry-run значения не проверяет). pos=sld,sld+3,endhost-1
  и pos=1,midsld-1 приняты движком (multisplit/fakedsplit/multidisorder).
- **tls_mod=...:sni=...** (manual §tls_mod): mods rnd,dupsid,rndsni,sni=,
  padencap; sni=domain заменяет SNI (проверено оффлайн: SNI заменён на
  example.org). %var/#var-подстановки — C-side (до lua).
- **in/out-range:** см. §2 args — -s1, -n4, x, a; для точного n нужен
  --wf-tcp-empty=1 (см. manual caution), иначе счётчик не учитывает пустые ACK.
- **--wf-tcp-empty=1 / --ipcache-hostname=1:** ipcache-hostname — по ману
  ЭКСПЕРИМЕНТАЛЬНАЯ (домены не 1:1 к IP, кэш перезаписывается, lifetime
  default 2 ч); для DNS-извлечения дополнительно --wf-udp-in=53 +
  --wf-filter-lan=0 (+ --wf-filter-loopback=0 при DNS на localhost); 1.0.8
  фиксит autohostlist с ipcache-hostname. Zero-phase (wssize/syndata) с
  hostlist'ами работает только при включённом ipcache-hostname.
- **Встроенные блобы:** движок резервирует имена fake_default_tls (680 B),
  fake_default_http (263 B), fake_default_quic (620 B) — доступны без --blob;
  попытка объявить --blob=fake_default_tls:... даёт duplicate blob name.
  Есть и в 1.0.7.
- **Flowseal-модули (не stock):** lua/blobs.lua (io.open-загрузчик),
  lua/wssize-compensate.lua (wssize_compensate — компенсирует уменьшение
  window-scale: на SYN запоминает shift, после cutoff восстанавливает th_win),
  lua/quic-upgrade.lua (quic_upgrade — на QUIC v1 Initial отправляет копию с
  v2 long header и padding до 1200 B через rawsend_payload_segmented). На
  stock 1.0.8 lib/antidpi они грузятся (--intercept=0 rc=0), нужные API/
  константы есть (find_tcp_option, TCP_KIND_SCALE, bitand, u32add); sandbox
  1.0.8: io.open/os.getenv ещё работают, os.execute вырезан. Runtime-
  поведение (fake/upgrade/compensate на пакетах) не проверялось — нужен
  живой стенд.
- **Валидация:** --dry-run НЕ проверяет Lua/correctness (мануал); полные args
  с --intercept=0 ловят загрузку Lua и несуществующие функции
  ("desync function 'no_such_function' does not exist", rc=87). Наш
  validate_lua сейчас передаёт только lua/blob-токены, поэтому имена
  desync-функций не проверяются — кандидат на усиление (без захвата).
- **1.0.8 новое, релевантное:** warn-only "WARNING ! Profile N (noname) has
  empty filter. Everything after this profile is unreachable." (пустой
  профиль в середине = ошибка конфига, rc=0); templates копируют
  filter_mark/filter_ssid_neg (nfqws2/Windows ssid), autohostlist+ipcache
  фикс, port-stripped hostname для redirect, sandbox "disable more syscalls",
  zero UDP checksum запрещён. Наши пресеты предупреждений не дают;
  args_golden зелёный.
- **Не копировать вслепую:** Flowseal-конфиги рассчитаны на их bin/,
  lua/blobs.lua и набор блобов; наш launcher сам объявляет блобы абсолютными
  --blob name:@path. Вендорить их lua-модули можно только отдельным решением
  и с живым A/B.


### 2.13 GGC, cache-miss и 403: внешние данные (2026-11-30)

Источник: `github.com/Runnin4ik/ggc-russia` (README, обновлён 2026-11-20;
public-аналитика ntc.party/Habr) + community-индекс Flowseal discussion #3423.
Тезисы, которые меняют нашу трактовку:

- **GGC — не anycast.** Имя `rrN---sn-….googlevideo.com` выдаёт сервер YouTube,
  DNS лишь резолвит его в IP кэша внутри сети оператора. Проверить, куда вы
  попали: `curl -4 -s "https://redirector.googlevideo.com/report_mapping?di=no"` →
  `<внешний IP> => <кластер> (<префикс>)`, кластер начинается с
  `rostelecom-`/`megafon-`/`comstar-`/`ertelecom-`/`transtelecom-`/`vimpelcom-`,
  иначе это не локальный GGC (CDN/Cloudflare/зарубеж).
  Региональные операторы тоже встречаются: пример из Воронежа без VPN —
  `kvant-voz4 (5.187.87.0/24)`; с включённой Amnezia — `pnpara-aq` через
  Cloudflare (AS13335). Поэтому report_mapping снимать **только при
  выключенном VPN/Amnezia/WARP**.
- **19–30 с и стоп — [Г] возможный cache miss, не установленный факт.**
  Локальный кэш может не иметь чанка, cache-fill к ядру Google режется ТСПУ,
  плеер переключается на внешний сервер и ловит шейпинг/RST. Но остановка
  после старта может быть и шейпингом/неудачным резервом; фильтрация может
  ломать сам cache-fill. TLS-таймаут происходит раньше медиа-запроса и промах
  кэша не доказывает. Для этого сбоя cache-miss не установлен.
- **403 на videoplayback** чаще: (1) несовпадение IP между youtube.com и
  googlevideo.com (VPN/сплит-туннель), (2) слишком агрессивный desync/большое
  окно портят заголовки. Для нас — не обещать «фикс» и проверять дефолтные
  стратегии без VPN.
- **6–10 с чёрный экран**: возможен таймаут отдельного узла пула. Community-рецепт
  (Turokirill, #251, Билайн Нск): не `0.0.0.0` (он убивает и живые узлы), а
  ремап **«IP живого узла того же пула → имя мёртвого»** в hosts, вручную.
  Это кандидат, не готовый фикс: донор должен пройти TLS с проверкой
  сертификата **для исходного имени** и отдать реальное медиа; 404 на HTTPS /
  этого не доказывает. При всех мёртвых TLS-узлах, сбое DNS или рабочем H3
  ремап не применять; IPv6/ротация CDN делают пин бесполезным.
- **Частичный отказ узлов ≠ один механизм.** У Turokirill на Билайне часть
  `rr` отвечала, часть нет — но при смене `rr` менялись и IP, и имя, поэтому
  «режут по IP» не доказано. Наш контроль на Ростелекоме: **тот же IP**
  отвечает контрольному `www.google.com`, но не видео-SNI (SNI-селективность).
  Минимальный различающий тест: на одном IPv4 с одним выходом и пресетом —
  TCP connect 443, затем TLS с видео-SNI и с контрольным SNI; отсутствие TCP
  = отказ до SNI, а не доказательство блокировки.
- Для desync важно покрывать **и TCP 443, и UDP 443** для `*.googlevideo.com`
  (у нас list-google покрывает оба); Kyber CH (2–3 КБ) может требовать других
  параметров фрагментации.
- **QUIC не отключать по умолчанию.** В классе «видео-TLS не проходит, H3
  работает» это уберёт единственный живой видеопуть. A/B «выключить QUIC»
  допустим только если тот же ролик реально играет по TCP/H2, а H3
  воспроизводимо сбоит. Аргумент «UDP идёт мимо zapret» для Default неверен:
  QUIC-профиль Google перехватывает UDP/443.
- 10.02.2026 youtube.com исключён из DNS НСДИ; полная блокировка + разгрузка
  ТСПУ — фон, объясняющий «то работает, то нет».

Практические выводы для сборки: добавили быстрый чек
`/api/youtube-report-mapping` («Куда направляет Google»), пишем
`report_mapping` в лог QUIC-батареи. **Discovery медиа-хостов для
force-QUIC больше не нужен вообще:** `--origin-to-force-quic-on=*:443`
(Chromium wildcard) работает — проверено на живом ролике: 7.04 МБ/20 с,
480p, 0 фризов, старт 234 мс. Это устраняет целый класс отказов «ролик
играет, а хост не нашёлся» (consent/бот-чек/автоплей в чистом профиле).
Ручной ввод хоста оставлен только как экспертный режим API (`hosts`).

## 3. Пресеты

11 release:

| Пресет | Назначение |
|---|---|
| `default` | база, 7 блоков: Discord Voice/Media/TLS, Google TLS, General TCP, QUIC Google/General |
| `default-alt` | default + Discord fake с `tls_mod=rnd,dupsid` |
| `auto` | default + `circular` (ротация после 3 сбоев; 60 с — окно счётчика, `--lua-gc=60` — GC) |
| `fake-only` | только fake Google TLS, диагностика/сети с простым DPI |
| `fakedsplit` | fake + fakedsplit |
| `fake-disorder` | fake + disorder (custom lua) |
| `fake-multidisorder` | fake + multidisorder |
| `hostfakesplit` | hostname fake + split |
| `multisplit-pure` | чистый multisplit |
| `multisplit-seqovl` | multisplit + seqovl |
| `tcpmd5-fake` | fake + tcp_md5; кандидат для сетей с фингерпринтом |

**YouTube WS — opt-in toggle (эксперимент).** Сегмент включается флагом
`youtube_ws_segment` (конфиг/UI) и работает с **любым** штатным пресетом:
launcher вставляет профиль googlevideo TCP/443 перед первым штатным блоком,
OFF даёт байт-в-байт прежние аргументы. Экспериментальные копии пресетов `default-test-yt`/`default-alt-test-yt`
удалены: toggle даёт те же аргументы побайтово, отдельные файлы не нужны.

- Старые блоки в копиях сохранены побайтово. Единственный ранний блок —
  TCP/443 для `googlevideo.com` и его поддоменов. Сохраняется пользовательский
  список исключений, но не импортируется общий список включений игр и доменов.
  `youtube.com`, QUIC, Discord и игры остаются со штатными правилами.
- `ipcache-hostname` позволяет выбрать профиль до ClientHello по уже известному
  имени. `wf-tcp-empty` нужен для компенсации окна в пустых ACK; дополнительный
  AND-фильтр сохраняет штатный захват и добавляет только исходящие пустые ACK на
  TCP/443. Этот захват не ограничен по домену; на общем IP ранний матч по кэшу
  может ошибиться, а на холодном кэше этот профиль может не выбраться на SYN.
- `-s1` → [`wssize_compensate`](../lua/wssize-compensate.lua) (SYN/ACK) →
  `x` → `wssize:wsize=1:scale=1` как у Flowseal. После первого исходящего
  payload Lua пересчитывает исходящее ACK-окно с пределом 65535. Далее штатный
  Google TLS fake + multisplit, ограниченные `-d10` и ClientHello; сама
  компенсация не отсекается на десятом пакете данных.
- `--dry-run` проверяет аргументы, не исполнение Lua и не воспроизведение.
  Это опыт с TCP-окном, не фикс QUIC или PMTU. В живом A/B нужно проверить
  SYN/ACK и восстановление окна, влияние на скорость и чужие домены на общем IP.
- **Полевой вывод 0.13:** на affected сетях видео идёт только по QUIC, TCP-путь
  к GGC мёртв; сегмент применять ТОЛЬКО вместе с включённым QUIC. Без QUIC он
  не заменяет видеопуть и ролик не вытащит.

- `presets/flaky.txt` — тестовый пресет (4190-4195, ACTIVE_GAME_UDP,
  repeats=12, `-d4`); в рабочем дереве отсутствует, не релиз, не возвращать.
- `blobs/ACTIVE_DISCORD_UDP.bin`, `ACTIVE_GAME_UDP.bin`, `stun2.bin` —
  записанные payload'ы для `payload=all` (voice/игры); `quic_google` —
  штатный QUIC-блоб. Новые TLS-блобы — `tools/make_blob.py`, размер и
  SNI-first проверять `tools/tls_blob_report.py`.
- Release-пресеты не содержат комментариев; тестовые `exp-*`/`cand-*` в
  релиз не входят.
- Сборка/проверка аргументов: `tools/args_golden.py compare`,
  `tools/check_arg_file.py`, `core.launcher.validate_args` (dry-run +
  `--intercept=0` для Lua).

Исторические ориентиры (одна проверенная сеть; не переносить на другие):

| Вариант | Результат/вывод |
|---|---|
| `default` | 84-100% в разных окнах; база, не гарантия |
| `auto` | 92.3%, фолбэк; на чистом окне выигрыша нет |
| `fake-only` | 90% / 67% на двух разных сетях |
| `hostfakesplit` | 47%, для проверенной сети слаб |
| `tcpmd5-fake` | 100% в чистом окне; кандидат для фингерпринта |
| multidisorder | 69.2%, хуже default на SNI-блоках |
| oob/syndata | 30-46%, не релиз, кандидаты для других сетей |

Проигравшие кандидаты не удалять: они могут выиграть на другой сети/прошивке.

## 4. Пути, данные и служба

| Путь | Роль |
|---|---|
| `zapret2_config.json` | user-конфиг; битый JSON откладывается в `.bad` |
| `games.json` | user-игры/домены/UDP; битый JSON — quarantine, не затирать |
| `VERSION` | версия для update-check |
| `data_version.txt` | маркер копирования onefile-данных |
| `lists/*-user.txt` | user-списки; не перезаписывать |
| `presets/custom.txt` | user-пресет |
| `logs/run.conf` | аргументы ручного/тестерного запуска |
| `logs/service_run.conf` | аргументы службы; binPath ссылается через `@` |
| `logs/zapret2.log` | операционный лог, секции service/launch/games/layout/test |
| `logs/winws2_last_stderr.log` | stdout/stderr движка |
| `logs/binpath_legacy_backup.txt` | старый binPath при миграции службы |

- Служба: имя `zapret2`; создание/изменение/удаление — Win32 API
  (`CreateServiceW`/`ChangeServiceConfigW`/`DeleteService`), чтение
  ImagePath — из реестра (не `sc qc` на длинных путях). Старые Win10/SCM
  могут искажать binPath; обязательна verify/rollback.
- `Start=4` и `DeleteFlag=1` у службы WinDivert — норма (драйвер грузится
  напрямую). Реален только мёртвый ImagePath; лечить repair, не удалением.
- Если winws2 убит, первый `sc start` иногда возвращает 1053/временный
  RUNNING. Это не доказательство причины/успеха: дождаться полного
  завершения и проверить startup/debug-лог.
- Остановка/удаление: сначала остановить обход, затем ждать выхода winws2,
  затем delete с ретраями (marked-for-deletion/1072).
- `winws2` искать/убивать по своему пути, не по имени: `ZapretController`
  фильтрует PID по binPath; service_manager — path-фильтр. Иначе вторая
  копия/тест убьёт чужой сервис.
- Служба из другой папки не трогается (ownership mismatch); ошибки
  установки откатывают старый `service_run.conf`/binPath.
- Onefile self-heal: системные `key_files` сверяются по sha256 с `_MEIPASS`;
  user-файлы не трогаются никогда. `app_root()` для frozen — каталог exe,
  не `__file__`: старый баг писал в binPath `%TEMP%\_MEI...`, после
  перезапуска служба оставалась с мёртвым путём.
- Отпечаток update-PUBKEY: `50DCECF29451`; приватный ключ — офлайн, вне
  репо. Обновление: подпись → validate_release → sha256 → apply/rollback.
- Конфиг `AppConfig`: `root_dir`, `last_profile` (`zapret1_*` — deprecated,
  не используются GUI), `game_filter_mode`, `discord_voice`,
  `discord_voice_mode`, `winws2_debug`, `autohostlist`, `ipset_catchall`,
  `discord_alt`, `fake_blob`, `tour_done`, `notice_done`,
  `dns_main_primary`, `dns_main_secondary`, `dns_reserve_primary`,
  `dns_reserve_secondary`. Сохранять только присланные ключи, валидировать
  типы, не мутировать shared cache до успешной записи.
- Встроенные игры: Wardogs (UDP 4192-4194; домены авторизации/лобби),
  Valorant (домены; UDP-правило пока нет), Fortnite (домены; UDP-правило
  пока нет), WARP stabilizer (по умолчанию off; fake на старте UDP-коннектов
  WARP). Custom-игры — лимиты 20 игр/50 доменов/10 портов/64 CIDR на игру.

### Тестер и диагностика (historical)

- `network_rate` считается без пингов и QUIC-класса; результаты привязаны к
  профилю, а не к «красивости» отдельного пакета.
- Перед прогоном — naked-базлайн; `collect_sanity_info` (dry-run + coverage);
  `engine_broken` при 0-1 профиле. `WinError 740` — не поломка.
- Порядок вердикта важен: `engine_broken` → misses → same_as_naked → ok →
  partial → no_bypass. `same_as_naked` симметричен — не добавлять фильтры.
- QUIC quirks — нейтральный статус, не fail; `H3_NONE` не красный.
- `rated`/`control` разделены; control/ALIAS не должны завышать network_rate.
- Recheck спорных: только домены, провалившиеся под лучшей стратегией;
  это задумано, не «повторный прогон всего».
- SYN/IP-блок: fake/split не лечат. Сначала canary/входящие/pktmon, потом
  вывод; «живой сервис упал на стороне» тоже возможно.
- После naked-теста защита должна восстановиться (service-aware), иначе
  пользователь остаётся без обхода.

## 5. Проверенные выводы и закрытые направления

Historical; перед новым выводом проверять текущий код и сеть.

- **SNI/повторы**: рабочий Discord-блок = fake + multisplit с repeats ≥7-8;
  доля google-фейков ≥90% перед реальным hello. Повторы разных/одинаковых
  фейков важны объёмом, не уникальностью. Блоб и позиция SNI на проверенной
  сети вторичны; огромные блобы снижают долю.
- **AWS**: `amazonaws.com` в list-general ломал DynamoDB/S3; удалён. S3 жив
  в голую на проверенной сети. Возвращать только точечно.
- **Discord uploads**: идут на GCS-домен, TCP-fallback нет; домен должен быть
  в списке. **Discord media/stream**: fake может ломать; чистый multisplit
  (auto strategy=3) — кандидат, но z2 default/auto не подтверждены как
  стабильные; историческое сравнение с Zapret 1 больше не поддерживается.
- **Voice 50000+**: входящие окнами режет внешний путь; fake/udplen/badsum
  клиентски не лечат. Рабочее — другой регион/CF-эндпоинт, WARP, переезд
  сервера. Не пинить голосовые hosts: номера ротируются. Мониторинг:
  Discord-лог `%APPDATA%\discord\logs\discord-webrtc*` (включить подробный
  лог в клиенте), старые `voice_flap_*` — в git-истории; pktmon при
  замерах может сам добавлять дропы, поэтому короткие окна/статические
  фильтры.
- **Game UDP**: рабочий рецепт Wardogs — fake `quic_google` ×10
  (аддитивная инъекция; оригинал проходит, если нет последующего
  split/disorder/DROP), `payload=all`, cutoff 4; блок обычно только на
  старте коннекта. WARP подтверждал UDP-блок.
  Диагностика: GUI «Анализ приложения» или старый `game_probe`; UDP-серверы
  видны только через захват (pktmon; старая dev-проба — в git-истории).
- **ipset catchall**: чинит stateful-DPI (AWS/Akamai/CF/Oracle), но ломает
  DO/Hetzner/OVH/Vultr/BuyVM; поэтому opt-in. CDN A/B обязателен.
- **WARP**: MASQUE/H3, UDP-порты 443/500/1701/4443/4500/8095/8443; падение
  WARP — часто оконная деградация UDP-пути, не общий канал. `GameFilter=udp`
  шлёт fake в туннель; не включать без понимания. Встроенная игра WARP
  stabilizer проверена без вреда, по умолчанию off. Мониторинг:
  `warp-cli status/stats`, логи `%ProgramData%\Cloudflare\`
  (`cfwarp_service_connection_stats.txt` / `cfwarp_service_log.txt`);
  признак — sent растёт, recvd стоит, pto_count растёт.
- **DNS/DoH**: YouTube «нет интернета» при живых других сайтах — часто
  браузерный DoH отдал мёртвый кэш-сервер; менять DoH внутри браузера.
  DoT 853 может быть закрыт, DoH 443 жив. `nslookup` не видит hosts —
  проверять системный resolver.
- **YouTube видео-путь 2026-11 (GGC/TLS-CH, не переоткрывать):** у части
  провайдеров TCP/TLS к локальным GGC-узлам googlevideo блокируется на уровне
  ClientHello (TCP/80/ICMP живы, TLS проходит только whitelist-SNI); fake/split
  НЕ лечат — route-class. Плеер YouTube 2026 — SABR-only (POST
  `serverAbrStreamingUrl`, per-format URL нет). Видео живо только по QUIC/h3,
  и его держит наш QUIC-fake; TCP-fallback к GGC мёртв. Не советовать
  «отключить QUIC»; DNS-steering/hosts-пин на глобальные IP не доказан
  (GET videoplayback = 404, нужен SABR POST). Детали и план 0.11 —
  `YOUTUBE_VIDEO_STALL_2026-11.md`.
- **SNI-троттлинг**: 200 + обрыв тела на большом ответе, малый сжатый ответ
  проходит, контроль CDN с другим SNI чист → троттл по SNI; добавлять домен
  в списки, hosts-пин не поможет.
- **Реестр РКН**: игры почти не представлены; нельзя массово вливать
  Fastly/CDN-записи. Telegram MTProto через сторонний WS-прокси — SKIP;
  веб-клиент прокси не поддерживает; IP-пины не лечат.
- **AI/геоблок**: OpenAI/Anthropic и др. не РКН, а гео-блок; нужен не-RU
  выход (WARP/релей), прямые пины бесполезны. Не гонять пачками.
- **GitHub**: исторически был IP-блок Fastly-подсети; hosts-пин —
  временное лечение, desync бессилен. Массовые пины не раздавать.
- **Закрыто/не переоткрывать без нового факта**: Amazonaws в списке;
  широкий ipset; голосовые hosts-пины; Telegram-прокси; «Починить GitHub»
  кнопка; Minecraft-пиннинг; блоб-ротация; Fixed WebView2 в основном архиве;
  «отключить QUIC» как универсальный совет (2026-11: на GGC-сетях QUIC —
  единственный живой видеопуть); попытки лечить GGC/TLS-CH desync; hosts-пин
  и DNS-steering googlevideo; «дыра» #17917 (googlevideo уже в list-google).

## 6. Инструменты: что осталось в 0.13

В `tools/` оставлено только то, что используется сборкой/CI/релизом или
обслуживанием (dev-пробы удалены при чистке 0.13, они в git-истории):

- CI и проверки аргументов: `api_smoke.py`, `args_golden.py` (+
  `args_golden.json`), `check_arg_file.py`, `js_bundle_check.py`,
  `status_contract.py`.
- Релиз и подпись: `release_publish.py`, `security/*`.
- Блобы/стратегии: `make_blob.py`, `tls_blob_report.py`.
- ipset и A/B: `ipset_candidates.py`, `ipset_diff_v3nilla.py`,
  `ipset_stage_merge.py`, `ab_candidate.py`.
- Внешние данные: `sync_dpi_detector.py` (снимок dpi-detector).
- `discord-fix/*` — standalone-фикс, на него ссылаются сборщики.

Быстрые команды:

```powershell
python tools\args_golden.py compare
python tools\check_arg_file.py --quoting
python tools\ab_candidate.py <preset>        # A/B, сам вернёт службу/WARP
python tools\tls_blob_report.py              # отпечатки фейков
```

Удалены при чистке 0.13 (остаются в git-истории): UI/dev-дампы
(`_ui_shots`, `ui_dump.*`, `ui_dump_server`, `dev_temp`), пакетные полигоны
(`pkt_verify`, `pkt_both`, `pkt_discord`, `pkt_s3`, `pydivert_sniff`),
сетевые пробы (`quic_probe`, `upload_probe`, `tls_ver_probe`), прогоны
пресетов (`run_preset`, `stat_preset`), `yt_probe_cdp` (заменён
диагностикой GUI).

Удалены при чистке, но остаются в git-истории (`0bd6626^`):

| Инструмент | Назначение |
|---|---|
| `_game_udp.py` | варианты UDP-обхода игры (udplen/fake/ipset; останавливает службу) |
| `game_probe.ps1/.bat` | фоновой лог TCP/UDP/DNS процесса игры |
| `ipset_diff_v3nilla.py` | честный coverage-diff адресами |
| `ipset_candidates.py` | отбор кандидатов из `theirs_only` |
| `ipset_merge_staged.py` | staged-слияние без замены релиза |
| `_rkn_relevant.py` | фильтр реестра по нашим семействам |
| `_rulist_diff.py` | diff реестра и ipset с риском для CDN |
| `voice_flap_monitor.py`, `voice_flap_watch.py`, `discord_webrtc_report.py` | мониторинг/сводка Discord RTC |
| `voice_cand.py` | запуск кандидата voice (опасно: останавливает службу) |
| `_measure_cold.py`, `_measure_wake.py` | старые замеры старта |
| `net_reset.ps1/.bat` | сброс сети/прокси/firewall — опасный, только осознанно |

Восстановить один файл для чтения/копии:
```powershell
git -C <repo> `
  show 0bd6626^:tools/_game_udp.py
```
Запускать старые скрипты только после просмотра: в них могут быть hardcoded
пути, `taskkill` по имени и остановка службы. Для ipset-пайплайна:
`ipset_diff_v3nilla.py --refresh` → `ipset_candidates.py` →
`ipset_merge_staged.py`; для реестра — `_rkn_relevant.py [--resolve]` /
`_rulist_diff.py`.

## 7. Архив

Исторические ревью, планы 0.9, handoff и research-заметки удалены при чистке
2026-10-24. Они остаются только в git-истории (`0bd6626^`); в публичные
документы чувствительные детали и локальные имена файлов не переносить.

## 8. Что не трогать

- Vendor `lua/*` (кроме `zapret-custom.lua`), `bin/*`, `windivert/*`,
  `blobs/*` — бинарники/апстрим; обновление только с источником и проверкой.
- `tools/*` — standalone dev-инструменты со своим CLI; не переносить их
  внутренние curl/tasklist-обёртки в product-код.
- `Windows build/*.zip`, `release.json(.sig)`, `hosts.txt` — release/data
  artifacts; hosts не парсить и не генерировать из кода.
- User-файлы (`lists/*-user.txt`, `presets/custom.txt`, `games.json`,
  `zapret2_config.json`, `logs/`) — не перезаписывать.
- `lists/ipset-exclude.txt` — системный; пользовательский —
  `ipset-exclude-user.txt`.
- Не ослаблять Ed25519 fail-closed и не откатывать обновления на «скачайте
  вручную»; не менять значения wire-статусов без синхронного фронта.
- Исторические «не баги» (проверять код перед выводами): `same_as_naked`
  симметричен; contested recheck намеренный; splice в full_analyzer;
  при 100% нет ложного no_bypass; `MainPage.bind` самолечится; блок-тайпы
  диагностики смотрят только `fail`.
- Старые raw-доки могут содержать чувствительные IP/провайдеров; не
  копировать, не цитировать в коммитах/релизах.

## 9. Проверки

Минимальная батарея перед сдачей (2026-11-14: `tests/` уже в репо):
```powershell
python -m compileall -q core server tools tests main.py build.py build_portable.py build_lite.py
python -m pytest -q tests
python -m pytest -q tools/security
python tools/api_smoke.py
python tools/args_golden.py compare
python tools/check_arg_file.py
python tools/js_bundle_check.py
python tools/status_contract.py
```

Сборка/релиз — `AI_DOCS/RELEASE_CHECKLIST.md`: `build.py` (PyInstaller spec,
фильтры корневых дублей cygwin/WinDivert), `build_portable.py` (Python
3.13.14 embeddable, `._pth`, pythonnet/pywebview), `build_lite.py` (батники,
без Python). `requirements.txt` должен включать `niquests[http3]`; без него
spec падает fail-loud. `VERSION` в корне и `core/config.py` держать
синхронно; 0.10 immutable, ассеты 0.11 — только pretty-имена.
Исторически spec уменьшил exe до ~13.7 МБ / zip ~13.5 МБ за счёт удаления
корневых дублей cygwin/WinDivert и лишних pythonnet-файлов.
## 10. Fix batch 2026-11-14 (service/tester/status/updater/probe-файлы)

- **Служба:** durable-журнал `logs/service_op_state.json` пишется ДО первой
  мутации install/remove/repair/start/stop; при старте GUI
  `recover_service_operation()` (через `server/session_recovery.py`)
  дозавершает/откатывает операцию к снимку prev (служба+conf+failure+running),
  orphaned → удаление; после 3 неудач RECOVERY_FAILED (не дёргает SCM каждый
  старт). `remove()`: refcounted pause SCM-recovery + проверка failure actions
  ДО delete, подтверждение отсутствия Win32+sc (1072 «marked for deletion» =
  НЕ успех), точный resume при неудаче. Ожидание winws2 -
  Toolhelp32 path-фильтр + `WaitForMultipleObjects` (fallback tasklist).
- **Статус:** `/api/status` читает Toolhelp32-снимок с TTL-кэшем 1 c
  (fallback tasklist), service status - `QueryServiceStatusEx` (fallback sc).
  Контракт полей не менялся; кэш ≤1 c на читающих путях, мутации — force.
- **Restart:** stop/start обхода сериализованы gate-локом (start ждёт
  медленный stop), повторный start того же профиля при поднятом обходе —
  дедуп 2.5 c (без второго stop/start).
- **ProcessProbe:** один PowerShell-вызов на тик (tcp+udp, DNS раз в 5 c)
  и rescan PID+UDP-порты одним вызовом; при сбое парсинга — прежний путь.
- **Тестер:** TCP16-20 бюджет `max(6, min(30, 64КБ/rate*1.5+2))` по измеренной
  скорости аплинка (кэш 300 c); `rc=28`+неполная загрузка = TIMEOUT, не
  DETECTED. H3 wall 6 c, close/grace/orphan-threads; после первого дедлайна в
  батарее — нейтральный `H3_NONE`/`h3_skipped`. Отмена батареи: `stop_event`,
  частичные результаты, `cancelled` в JSON; CDN-скан — ранние выходы.
- **Probe-файлы (B7):** `<root>/runtime/probe/` с именами pid+rand8,
  ОТНОСИТЕЛЬНЫЙ `--hostlist=runtime\probe\...` (НЕ temp/absolute: absolute
  paths исторически ломались, temp триггерит AV), `--chdir` fallback +
  проверка stderr; legacy `lists/list-probe.txt`, `lists/ipset-probe.txt`,
  `presets/_probe_cdn.txt` чистятся. `/runtime/` в `.gitignore`, build/spec/
  collector/updater его не включают (build.py/build_lite.py дополнительно
  вычищают `updater.RUNTIME_FILES`, напр. `lists/zapret-auto.txt`).
- **CDN-стабилизатор:** пишет в `lists/list-include-user.txt` /
  `lists/list-exclude-user.txt`, bundled-списки не мутирует.
- **Portable runtime:** в `app/update_manifest.json` аддитивная секция
  `runtime {rev, python, packages, files[python/...=sha256]}`; `apply_portable`
  распаковывает в `python.new` с sha256, переключение — батник после выхода
  GUI (`move python→python.old`, `python.new→python`, rollback при сбое);
  post-check VERSION/файлы/runtime; при отсутствии runtime — fail-closed
  «переустановите portable». `/update-check` отдаёт `runtime_warning`, UI его
  показывает. **0.10→0.11 первым хопом python/ не доставит** — release notes
  требуют переустановки portable из архива.
- **Диагностика:** per-check guard (упавший чек = skip/warn, отчёт всегда);
  DNS backup v2 (все v4/v6 + static-флаги, restore всех адресов); games lock;
  DNS current_status через один PS/.NET-запрос (~0.83 c vs 3.42 c).
- **Живая приёмка не выполнялась** (unit/read-only замеры): SCM install/remove/
  repair/restart, portable-апдейт, тестер/H3/CDN, DNS apply/reset, Win10.
