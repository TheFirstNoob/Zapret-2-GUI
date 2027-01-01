# Итог аудита `Breakerofcode73/Lua` — 01.01.2027 (приватно)

Объект: `https://github.com/Breakerofcode73/Lua`, commit `0c6d5c4`, 31 .lua-файл. Локальный клон: `C:\Users\TheFirstNoob\Documents\Zapret2-Internal\research\breakerofcode73-lua`. LICENSE отсутствует, README = `# Lua / scripts`. Ничего не публиковалось и не коммитилось; в `Zapret-2-GUI` изменений нет.

## Короткий вердикт
- Это **не единая система**, а сборник: 2 рабочих генератора + большой адаптивный черновик + набор слабых дублей/набросков.
- **Главная ценность:** `tls_gen.lua` (+`tls_keys.lua`) и `udp_gen.lua`. Это генераторы фейковых payload'ов, а не готовые обходы.
- **Брать целиком нельзя.** Адаптивный движок загружается, но это не UCB-выбор, а FSM; грузить без `zapret-auto.lua`, без тегов `strategy=N` и без документации нельзя. `domain.lua`/`domain_adaptive_test.lua` падают на старте в нашем окружении; `tgws_bypass.lua` падает без отсутствующего `desync_util.lua`.
- **Лицензии нет** → код нельзя копировать в публичный репозиторий; можно изучать идеи/форматы и писать своё.

## Что реально проверено (winws2 1.0.9 / LuaJIT 2.1, интерпретатор, без live-перехвата)
- `loadfile`-проверка: **30/31** файлов синтаксически грузятся; `oob_split.lua:19` — ошибка LuaJIT из-за Lua 5.3 оператора `|`.
- `tls_gen` вместе с `tls_keys` работает: `build_tls_clienthello` вернул 1954 B (default), chromium 2018, firefox 1891, safari 1537, curl 322, go 270, nodejs 254, yandex 1780, random 313. Требует `tls_keys.lua` до `tls_gen.lua`; `tls_keys` ставит periodic timer (200 мс), поэтому `--intercept=0` сам не завершается — нужен `os.exit`/таймаут.
- Стоимость: 10 генераций chromium — 0.202 с CPU (≈20 мс на вызов). Для hot-path стоит заменить реальную ECDH на случайные байты нужной длины; для одиночных fake терпимо.
- `udp_gen` работает: dns 35 B, stun 96, ntp 48, discord 74, wireguard 148, dtls 1200; 200 DNS-генераций < разрешения os.clock.
- `adaptive_engine.lua` / `_hardened` / `.v2-candidate` и `strategy_pack.lua` компилируются и грузятся (проверка субагента), но `domain.lua` — exit 87 (`D:/...` путь), `domain_adaptive_test.lua` без `--writable`/`domains.txt` — тоже, `tgws_bypass.lua` — exit 87 (`DU`/desync_util отсутствует).

## Главные находки
1. **Адаптивный движок** — три почти одинаковых FSM-варианта (`adaptive_engine`, `hardened`, `v2-candidate`). UCB считается только для диагностики и на выбор не влияет; выбор — последовательная эскалация 1→K после ошибки, откат после 10 успехов, unknown→cooldown, pinning на соединение. Состояние только in-memory; `domain.lua` к нему не подключён; в базовой версии нет `reqhost` (учится по IP). Нет README/конфига/тестов. Идея стоящая, но 1000 строк кода лучше переписать в ~150–250 строк под наш `zapret-auto.lua` и тесты.
2. **Доменная часть** — 2 почти идентичных файла; `domain.lua` жёстко пишет/читает `D:/zapret2-adaptive-engine-refactored/...`, `domain_adaptive_test.lua` — `../lists/` плюс записи `generated-*.txt` прямо на `--lua-init`; в нашем репо нет `lists/domains.txt`, `--writable` для default не задаётся; `list-discord.txt` не читается (23 из 24 записей теряются в тесте). Отклонить.
3. **`strategy_pack.lua`** — 8 стратегий, часть дублирует отдельные файлы (`random_split`, `chunked_payload_slow`); его chunked-версия без direction/payload-guard и с конфликтом имён таймеров. Брать только по одной функции после проверки.
4. **Малые стратегии** в основном слабее stock: off-by-one в позициях, нет сегментации fake, `http_metodeol.lua` конфликтует со stock `http_methodeol` и портит HTTP, `tcp_ts_negative.lua` — no-op, `fake_quic_retry.lua` — пустышка, `write-test.lua` пишет файлы при загрузке, `oob_split.lua` — parse error, `ipv6_ext_chain.lua`/`syn_fin_ack_probe.lua` — наброски. `fake_ip_misdetection.lua` — единственный новый примитив (tuple spoofing), но без A/B не нужен.
5. **`quic_gen.lua`** — осмысленный, но без `quic_transport_parameters` (0x0039); наш `quic_google` уже валидный 1200 B Initial с TP — новизны мало.
6. **Безопасность:** сетевых клиентов/`os.execute`/`io.popen`/`loadstring` нет (по статическому скану); но `domain*.lua` пишет файлы на load, `write-test.lua` тоже; `tls_keys` — постоянный таймер; `chunked_payload_slow` — до ~130 таймеров/CH без отмены; `polymorph` мутирует `desync.arg`; `fake_ip_misdetection` шлёт спуфенные адреса/порты.

## Что бы взял / что дальше
1. **`tls_gen` + `tls_keys` — единственный сильный кандидат.** Только как opt-in лабораторный генератор: сначала заменить реальную ECDH на случайные байты (сохранив размеры key_share), убрать timer, добавить unit-тесты структуры CH, сверить с реальными захватами, A/B против `google_tls`.
2. **`udp_gen` — второй кандидат**, но выборочно: 4–6 протоколов (STUN/TURN, DNS, WireGuard, SRTP/SRTCP, DTLS, Discord IP discovery), golden-тесты и проверка длины SRTCP; остальное не тащить.
3. **Адаптивный FSM** — только идея; прежде чем кодить, нужен контракт (какие стратегии 1..N, success/failure, state), тесты на sandbox-харнессе и A/B. Не сейчас, после нормального случая.
4. **`adaptive_sni`/`fake_sni_mismatch`** — idea на A/B, но дублируют композицию stock; off-by-one и hardcoded `tcp_ts_up` нужно исправлять.
5. В ближайшее время: **ничего из сборника не подключать в default**. Он не является готовым продуктом и без LICENSE не должен попадать в публичный репозиторий.

## Отчёты
- `adaptive.md` — 9 разделов, аудит adaptive/domain/strategy (49 КБ).
- `payloads.md` — аудит 21 генератора/малой стратегии (34,8 КБ).
- `syntax_runner2.lua`, `smoke_tls_runner.lua`, `smoke_tls_fps.lua`, `smoke_perf.lua` — мои smoke-проверки; `probe/` — копии, которыми проверял субагент.

## Addendum: Flowseal discussion #19241 (01.01.2027)

Ссылки пользователя — два комментария в публичной дискуссии Flowseal (`обсуждение своих собственных zapret2 Lua`), автор **NotaPlayer1545**:
- `discussioncomment-20074573` (2.12.2026) — описание и вложение **tls_gen.lua**;
- `discussioncomment-19996052` (29.11.2026, ред.) — описание и вложение **quic_gen.lua**.

Это не ещё два новых скрипта, а исходные посты к двум генераторам, которые уже есть в клоне. Файлы сохранены локально: `flowseal-discussion-19241.html`, `flowseal-discussion-19241.txt`, `attached-tls_gen.lua.txt`, `attached-quic_gen.lua.txt`.

### Сверка вложений с клоном
- `attached-quic_gen.lua.txt` = `quic_gen.lua` (SHA совпал). Описание уже устарело в одном: `crypto` — число *дополнительных фейковых* CRYPTO-фреймов; сам настоящий TLS ClientHello всегда вставляется отдельным CRYPTO-фреймом (`quic_gen.lua:168-171`), т.е. `crypto=0` не значит «без CRYPTO». Замечание из `payloads.md` про отсутствующие `quic_transport_parameters` (0x0039) остаётся в силе.
- `attached-tls_gen.lua.txt` (28 912 B) **старее** клонового `tls_gen.lua` (42 202 B): diff 298+/95-. Старая версия **не требует `tls_keys.lua`** (в примере комментария его нет) и работает с `zapret-lib.lua` + `zapret-antidpi.lua` — проверено: 8 отпечатков генерируются, chromium 534 B, firefox 599, safari 315, curl 322, go 270, nodejs 254, yandex 558, random 301; 10 генераций — 0.016 CPU-с (≈1.6 мс/CH).
- Новая версия из клона добавляет `tls_keys.lua` (настоящие X25519/NIST-ключи, таймер refill 200 мс), больше отпечатков/kyber/curve и ~20 мс/CH. Если делать лёгкий лабораторный вариант — **старое вложение из комментария может быть удобнее** как основа (без таймера и тяжёлой криптографии); библиотеку `tls_keys`/новые профили тогда не тащим.
- В примерах автора есть `--lua-init=@blobs.lua` и блоб `stun`; в клоне и нашем репо `blobs.lua` нет (в наших доках он числится Flowseal-модулем, не stock). Значит примеры нельзя переносить 1:1; их надо адаптировать под наши blob-объявления.
- Комментарий по tls_gen обещает, что DPI «посчитает фейк валидным TLS, прочитает домен и перестанет анализировать соединение» — это гипотеза автора, на нашем трафике не проверялась. Исходный пример — профиль `Domain TLS из general (ALT10).bat` с `--template=i/h`, `--import`; в нашем preset-билдере таких шаблонов нет.

### Что это меняет
- Подтверждает приоритет `tls_gen` (уже был №1) и даёт более дешёвую старую версию без `tls_keys`/timer для возможного lab-прототипа.
- `quic_gen` остаётся низкоприоритетным: вложение идентично клону, наших замечаний не снимает; ценность — только для произвольного домена/DCID как DPI-фейк.
- План действий (`SUMMARY.md` выше) не меняется: ничего не в default, без LICENSE не копировать, при эксперименте — tls_gen (старая/новая версия по выбору) + A/B.

## Addendum 2: Live A/B старого tls_gen (01.01.2027 ~22:48)

Перед тестом найдены SNI-блокируемые сайты (`classify_block`): `www.facebook.com` (SNI blocked, benign SNI passes on 31.13.72.36), `rutracker.org` (SNI blocked), `www.linkedin.com` (SNI blocked). Без записи в hostlist текущий default их не берёт (curl 000/timeout).

Сделаны два временных appended-профиля на 443/tls для одного hostlist (facebook.com, rutracker.org, linkedin.com):
- **stock**: `fake:blob=google_tls:tcp_ts=-1000:repeats=8` + `multisplit:pos=1,midsld:seqovl=681:seqovl_pattern=google_tls` (те же параметры, что в текущем default general-профиле);
- **tlsgen**: старая версия из комментария Flowseal (`attached-tls_gen.lua.txt`), `fake_tls_clienthello:blob=ab_tls:domain=www.google.com:fingerprint=chromium` + `fake:blob=ab_tls:tcp_ts=-600000:repeats=6`.

Оба варианта прошли `launcher.validate_args(check_lua=True)`, служба успешно перезапускалась с каждым.

| URL | stock google_tls | old tls_gen |
|---|---|---|
| https://www.facebook.com/ | 200, tls .64s, total 1.93s | 200, tls .11s, total .63s |
| https://rutracker.org/ | 301, tls .21s, total .31s | 301, tls .26s, total .45s |
| https://www.linkedin.com/ | 200, tls .30s, total 1.12s | 200, tls .10s, total .46s |

Вывод: **на этих SNI-блоках tls_gen не дал качественного выигрыша — stock google_tls сработал так же**. Разница по времени — единичный замер (влияет прогрев CDN); не статистика. Это подтверждает: для таких SNI-блоков достаточно добавить домены в пользовательский hostlist, новый генератор не нужен. Его ценность остаётся только гипотезой для других классов (16KB/DATA-блок), где нужен более реалистичный/иной ClientHello.

После A/B восстановлен исходный `service_run.conf` (SHA-256 `9A6E3647…`, 4328 B); `zapret2` Running. Временные conf/hostlist лежат в этой audit-папке (`ab-stock-google-tls.conf`, `ab-tlsgen.conf`, `ab-targets.txt`, `service_run.before-tlsgen-ab.conf`); пользовательские списки не менялись.
