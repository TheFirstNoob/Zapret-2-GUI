# Observer в 0.14 — нужна ли и как ограничить (2026-12-25 утро)

Вопрос владельца: после вывода, что QUIC+WS — не объяснение, нужна ли наблюдательная проверка в программе; и не задевает ли она встречные адреса/игры/другие сайты — если чисто YouTube, надо ограничивать.

## Позиция

- Да, для сбора пользовательской статистики (распространённость `ncamsa`/`tzamsa` и т. п.) observer полезен — иначе у нас один СПб-полигон.
- Но это **не fix и не должен зависеть от QUIC/WS**: пусть пишет фактический режим (QUIC/TCP, WS/fixer/legacy) и работает в обеих ветках. Проверка должна быть отдельным opt-in диагностическим переключателем, по умолчанию выключенным.

## Что прототип задевал (важно)

1. `stall_watch` был вставлен в профили `list-google` — это 15 доменов: youtube.com, youtu.be, googlevideo.com, ytimg.com, googleusercontent.com, ggpht.com, youtube-nocookie.com, youtubekids.com, youtubei.googleapis.com, youtubeembeddedplayer.googleapis.com, wide-youtube.l.google.com, youtube-ui.l.google.com, play.google.com, google.ru, jnn-pa.googleapis.com. То есть не строго YouTube; попадают Google/play/google.ru.
2. Глобально добавлялись `--wf-tcp-in 443` и `--wf-udp-in 443`. Это WinDivert-захват **входящего 443 для всех сайтов и игр**. Observer-функция в других профилях не стоит и логирует только Google-профиль, но перехват/прогон пакетов становится шире, чем YouTube.
3. Наблюдатель read-only (пакеты не меняет; VERDICT_PASS), но глобальный inbound-захват — реальное изменение поля зрения/нагрузки. Обещать «не задевает» нельзя.

## Как ограничить

- Сделать отдельный список YouTube-доменов (например `list-youtube-watch.txt`): googlevideo.com, youtube.com, youtu.be, ytimg.com, ggpht.com, youtubei.googleapis.com, youtubeembeddedplayer.googleapis.com, wide-youtube.l.google.com, youtube-ui.l.google.com, youtube-nocookie.com, youtubekids.com, googleusercontent.com, jnn-pa.googleapis.com (решить, нужны ли googleusercontent/ggpht). Исключить play.google.com/google.ru из наблюдателя.
- Проверять возможность ограничить inbound 443 по IP-диапазонам Google через `--wf-raw-filter` (WinDivert filter), чтобы не захватывать весь мир. Если невозможно/сложно — варианты: (а) оставить глобальный inbound только при явно включённом opt-in с предупреждением; (б) не встраивать observer в 0.14, оставить как отдельный ручной лаб-скрипт.
- Без inbound захвата observer видит только исходящие `flow_start`/`ch`/`quic_initial` — теряет `first_data`/`data_gap`/ServerHello, то есть основную ценность. Поэтому «lite-outbound» не решение.

## Рекомендация

Сначала проверить, можно ли сузить inbound capture; если да — делать отдельный opt-in переключатель только для YouTube-доменов, с шапкой режима и ротацией лога. Если нет — не тащить в 0.14 глобальный inbound ради наблюдателя; оставить как ручной лабораторный инструмент для желающих (или предупредить, что перехват 443 идёт для всех).

## Реализовано 25.12

- Добавлен opt-in `youtube_stall_watch` + UI «YouTube: диагностика обрывов».
- Inbound 443: НЕ глобальный `--wf-tcp-in`, а `--wf-raw-part` с 78 Google/GGC IPv4-префиксами; Lua дополнительно фильтрует YouTube-домены. Прочие сайты не захватываются; прочие Google-домены могут пройти через WinDivert-фильтр, но не логируются и не изменяются.
- Полный goog.json не влезает в лимит инструкций WinDivert (err 87), поэтому 78 приоритетных диапазонов. IPv6 не покрыт.
- Детали и runtime-тест: `experiments/2026-12-25-watch-toggle-implementation.md`.
