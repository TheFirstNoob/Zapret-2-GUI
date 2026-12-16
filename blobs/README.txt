СПРАВОЧНИК БЛОБОВ (актуально 2026-12-16; winws2 1.0.9)

Файлы — бинарные payload для --lua-desync. Каталог сверен с фактическим
содержимым: 41 файл (без README), 11 штатных пресетов.

1. ИСПОЛЬЗУЮТСЯ ШТАТНЫМИ ПРЕСЕТАМИ
   - tls_clienthello_www_google_com.bin — google_tls (TLS fake) во всех штатных пресетах.
   - quic_initial_www_google_com.bin — quic_google (QUIC fake) во всех штатных пресетах.

2. БЛОБ-ПИКЕР В GUI (config.fake_blob; server/api_blobs.py)
   Показывает все 19 файлов tls_clienthello_*.bin. Ключ = имя без
   префикса tls_clienthello_ и суффикса .bin; пустой fake_blob = значение
   из пресета (google). Это кандидаты для перебора, не «рабочие» по умолчанию.

3. НЕ ПОДКЛЮЧЕНЫ К ШТАТНЫМ ПРЕСЕТАМ (21 файл)
   Остальные quic_initial_*, ACTIVE_*, fake_http_ovhcloud.bin, stun*.bin,
   zero_*.bin, tls_* (кроме tls_clienthello_*): исторические или
   экспериментальные кандидаты; сохранены в репозитории; не удалять
   без отдельного решения; не считать действующим обходом.

4. ИЗВЕСТНЫЕ ДУБЛИ/ДЕФЕКТЫ (не полагаться как на отдельные валидные блобы)
   - tls_4pda — байт-в-байт копия tls_clienthello_iana_org.bin (SNI iana.org), а не 4pda.
   - tls_iana_big — повреждённый TLS ClientHello (по аудиту 16.12), не выбирается пикером.
   - quic_initial_steamcommunity_com.bin == ACTIVE_DISCORD_UDP.bin.
   - quic_icloud == quic_initial_icloud_com.bin.
   Дубли — не причина удаления: эти файлы оставлены как есть.

Примечание: windivert_part.* в этой папке не лежат (это не Zapret 1).