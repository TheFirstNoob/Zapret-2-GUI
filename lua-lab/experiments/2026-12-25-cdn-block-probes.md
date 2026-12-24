# 2026-12-25 ~00:10 — голые пробы проблемных CDN без WARP и с WARP

Цель: понять тип блокировки. Цели — те же `ncamsa`/`tzamsa` IP:
- bad1 `209.85.226.148` (`rr4---sn-u15hn5-50.googlevideo.com`)
- bad2 `173.194.153.98` (`rr2---sn-oj5hn5-5t.googlevideo.com`)
- bad3 `74.125.8.85` (`tzamsa-as`)
- контроль good `74.125.100.74` (`rr5---sn-5hne6nsz.googlevideo.com`)

## Без WARP

- TCP connect :443 — OK у всех, 59–83 мс (SYN/SYN-ACK проходят).
- TLS handshake через Python ssl: для всех трёх bad IP и для **actual SNI, `www.google.com`, `example.com` и no-SNI** — `TimeoutError` ~4.06 с; TLS 1.2 и TLS 1.3 одинаково.
- Контроль `74.125.100.74`: все SNI (включая no-SNI) TLS 1.3 OK за ~0.15 с.
- Порт 80 у bad1: TCP connect OK, `GET /` → настоящий `HTTP/1.1 404 Not Found` от `Server: gvs 1.0` (Google Video Server) с актуальной датой. Значит сервер жив и доступен.
- Порт 443 plaintext HTTP: TCP connect OK, GET отправлен — ответа нет за 2 с. 8443 — timeout (порт закрыт/не отвечает).
- DNS 8.8.8.8, 1.1.1.1, 77.88.8.8 дают тот же A-адрес.

## Через WARP

- `warp-cli connect` → Connected, healthy.
- TLS 1.3 с actual SNI для bad1, bad2, bad3 — OK за 0.14–0.2 с; HTTPS `GET /` → HTTP 404 за 0.15–0.26 с.
- В первой матрице несколько первых проб (bad1 no-SNI, bad2 actual) дали timeout; повторный hostname-ориентированный прогон после прогрева прошёл для обоих bad host (и bad1, и bad2). Похоже на транзиентность/порядок, не устойчивый блок.
- После теста WARP отключён (`warp-cli disconnect`, Disconnected), состояние восстановлено.

## Интерпретация

1. Это **не SNI-фильтр**: один и тот же IP режется с любым SNI и без SNI.
2. Это **не TLS-версия и не ClientHello-пейлоад**: TLS 1.2/1.3, разные SNI — одинаковый timeout.
3. Это **не 16-КБ лимит** и не мёртвый сервер: на 80 порту gvs отвечает 404; 0 байт ответа на 443 после ClientHello.
4. Это **path-dependent**: через WARP те же IP:443 отвечают TLS и HTTP; без WARP — тишина.
5. Значит, блокировка привязана к маршруту/паре destination IP:443 (вероятно, ТСПУ/операторская фильтрация конкретных CDN-эндпоинтов), а не к содержимому TLS или окну TCP.
6. Практический вывод: wssize/rxdesync здесь нечем помочь; DNS не меняет ответ; смена маршрута (WARP) или выбор другого CDN-кластера — рабочие рычаги. Это согласуется с тем, что WARP у владельца «100% гарант».
