СПРАВОЧНИК БЛОБОВ (актуально 2026-12-16; winws2 1.0.9)

Файлы — бинарные payload для --lua-desync. Каталог сверен с фактическим
содержимым: 20 файлов (без README), 11 штатных пресетов.

1. ИСПОЛЬЗУЮТСЯ ШТАТНЫМИ ПРЕСЕТАМИ
   - tls_clienthello_www_google_com.bin — google_tls (TLS fake) во всех штатных пресетах.
   - quic_initial_www_google_com.bin — quic_google (QUIC fake) во всех штатных пресетах.

2. БЛОБ-ПИКЕР В GUI (config.fake_blob; server/api_blobs.py)
   Показывает все 19 файлов tls_clienthello_*.bin. Ключ = имя без
   префикса tls_clienthello_ и суффикса .bin; пустой fake_blob = значение
   из пресета (google). Это кандидаты для перебора, не «рабочие» по умолчанию.

3. ОСТАЛЬНОЕ
   Других payload нет. 21 неиспользуемый/дублирующийся файл (старые quic,
   stun, tls, zero и т.п.) удалён при чистке 16.12; история — в git.

Примечание: windivert_part.* в этой папке не лежат (это не Zapret 1).
