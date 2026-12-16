# Release readiness 0.13 (черновик)

> **HISTORICAL — опубликованный 0.13 (winws2 1.0.8).** Не руководство для 0.14; актуальное состояние — `../STATE.md`.

> Статус: **опубликован 2026-11-30**. Тег `Pre-Release-0.13`
> (коммит `435b491`), 8 pretty-ассетов, подпись `50DCECF29451`:
> https://github.com/TheFirstNoob/Zapret-2-GUI/releases/tag/Pre-Release-0.13
> Этот файл — практический план сборки, чтобы не потерять имена, порядок и
> fail-closed проверки.

## 1. Идентичность версии

- Версия: **0.13**; тег **Pre-Release-0.13**; имя релиза tool ставит
  «Pre-Release 0.13».
- Должны совпадать:
  - VERSION в core/config.py (VERSION = "Pre-Release 0.13");
  - корневой файл VERSION (тот же текст);
  - README: текущая версия и «Что нового»;
  - CHANGELOG: раздел 0.13 (без внутренних проб и удалённых артефактов).
- Движок: bin/winws2.exe = zapret2 **1.0.8** (657 920 B). sign_release.py
  сверяет версию движка внутри portable/lite с bin/winws2.exe.
- Перед тегом обновить устаревший заголовок AI_DOCS/AGENTS.md (там ещё 0.11.1)
  и другие «текущая версия» в доках.

## 2. Зависимости и окружение

- Windows x64; для EXE — PyInstaller; для portable — системный Python **3.13**.
- Установить: pip install -r requirements.txt; для EXE: pip install pyinstaller.
- Прямые зависимости: pywebview==6.2.1, niquests[http3]==3.21.2. Остальные
  строки requirements — транзитивные пины.
- cryptography **удалена в 0.13** (была нужна только удалённой QUIC-батарее/
  raw-клиенту). Не возвращать без реального импорта в коде. Проверка:
  grep -R "import cryptography" core server main.py пусто.
- portable тянет embeddable Python и pip из сети; сборка воспроизводима
  только при pinned requirements и Python 3.13.

## 3. Сборка (порядок)

Из корня репозитория, чистое рабочее дерево до сборки (кроме ожидаемых
Windows build артефактов):

~~~powershell
python build.py
python build_portable.py
python build_lite.py
~~~

Результаты (канонические имена — в git/Windows build, их не переименовывать):

| Сборка | Канонический файл | Pretty-имя на GitHub Release |
|---|---|---|
| Full EXE | Windows build/Zapret2GUI.zip (+ .sha256) | Zapret2GUI-Full-PyInstaller.zip (+ .sha256) |
| Portable | Windows build/Zapret2GUI-portable.zip (+ .sha256) | Zapret2GUI-portable-Recommended.zip (+ .sha256) |
| Lite | Windows build/Zapret2GUI-lite.zip (+ .sha256) | Zapret2GUI-lite-CMD.zip (+ .sha256) |

Дополнительно:
- build.py кладёт в архив Zapret2GUI.exe + hosts.txt + LICENSE +
  THIRD_PARTY_NOTICES.
- build_portable.py кладёт app/, python/, install.cmd, README, лицензии и
  **секцию runtime в app/update_manifest.json**; без неё release_publish
  откажется.
- build_lite.py сам прогоняет dry-run всех 11 пресетов и кладёт VERSION/README
  с версией; в lite проверять start-default-youtube-ws.bat,
  start-default-alt-youtube-ws.bat, service-install-youtube-ws.bat и пункт 7
  в service.bat.
- Windows build/DiscordCloudflareFix-standalone.zip — НЕ ассет релиза (8
  ассетов = 3 zip + 3 sha + release.json + release.json.sig); остаётся в
  репозитории для ссылки из README.

Текущие размеры и sha256 (0.13-pre, локально собраны):
- exe zip: 22 149 315 B (21.1 MB), sha256 9bcbb6590a2fb9ed94ed83270934b0128da6733db8ad80d1705838f8f7b6771f;
  внутри Zapret2GUI.exe, FileVersion 0.13.0.0, ProductVersion Pre-Release 0.13.
- portable: 18 678 105 B (17.8 MB), sha256 6914f8f1773f11addaeb566a915ef22f6845a098b392c173255f8d697afdd9c0;
  runtime rev 070a007233a8483c, cryptography в архиве НЕТ.
- lite: 1 805 794 B (1.7 MB), sha256 91170b40ebe59543917982c727e11bc5e9eec5f5519b135c5e7a68e013dddf0b;
  VERSION внутри = Pre-Release 0.13, wssize-батники на месте.
- exe zip > 20 MB — jsDelivr его не отдаёт; portable/lite проходят и годятся
  для зеркала. GitHub — основной источник для Full.

## 4. Гейты перед подписью

~~~powershell
python -m compileall -q core server tools main.py build.py build_portable.py build_lite.py
python -m pytest -q tests
python -m pytest -q tools/security
python tools/api_smoke.py
python tools/args_golden.py compare
python tools/check_arg_file.py
python tools/status_contract.py
python tools/js_bundle_check.py
git diff --check
~~~

Ожидаемо: tests зелёные (0.13-pre: 420 passed), security 47, остальные ИТОГ: OK.
Плюс live-смоук перед публикацией: install/start/stop/remove службы, окно
YouTube «с QUIC» и «как браузер», toggle wssize OFF/ON, lite-батники,
обновление 0.12 portable → 0.13 (см. п.7).

## 5. Подпись (офлайн-ключ)

Ключ лежит ВНЕ репозитория (zapret2_update_signing_key.txt + бумажная копия).
Команда:

~~~powershell
python tools/security/sign_release.py --version 0.13 --tag Pre-Release-0.13 --key C:\offline\zapret2_update_signing_key.txt
~~~

Проверки инструмента (fail-closed):
- все три канонических zip есть; иначе отказ;
- VERSION внутри portable/lite = 0.13;
- движок внутри portable/lite = bin/winws2.exe (1.0.8);
- в exe-zip есть Zapret2GUI.exe, считается его sha256;
- подпись самопроверяется; отпечаток ключа должен быть **50DCECF29451**.

Пишет release.json + release.json.sig в корень репозитория.

## 6. Коммит и dry-run публикации

1. Закоммитить в main: канонические Windows build/*.zip + .sha256,
   release.json, release.json.sig, VERSION, core/config.py, README.md,
   CHANGELOG.md, AI_DOCS. git status должен быть чистым.
2. Подготовить release notes (короткий md, не весь CHANGELOG): значимые
   изменения + предупреждения; инструмент сам допишет блок SHA256 по
   pretty-именам.
3. Проверка:

~~~powershell
python tools/release_publish.py --version 0.13 --tag Pre-Release-0.13 --notes C:\path\release-notes-0.13.md --dry-run
~~~

Ожидаемо: 8 ассетов (pretty-only), RC=0. Важно: publish создаёт тег от main
и НЕ проверяет чистоту git — коммит обязателен ДО запуска.
4. После успешного dry-run (и только после ревью) — publish:
   сначала можно с --keep-draft, проверить draft, затем публикация.
   Релиз immutable: повторная публикация невозможна.

## 7. Ассеты и пост-проверки

На GitHub Release — только pretty-имена:
- Zapret2GUI-Full-PyInstaller.zip + .sha256
- Zapret2GUI-portable-Recommended.zip + .sha256
- Zapret2GUI-lite-CMD.zip + .sha256
- release.json, release.json.sig
Итого 8. Канонические имена на релиз не загружать (они остаются в git для
jsDelivr-зеркала).

После публикации:
- проверить release.json по jsDelivr:
  https://cdn.jsdelivr.net/gh/TheFirstNoob/Zapret-2-GUI@Pre-Release-0.13/release.json
  (и подпись/8 ассетов/размеры);
- живой апдейт 0.12 portable → 0.13 через GitHub (runtime-секция, подпись,
  sha256, перезапуск);
- сверить SHA256 в описании релиза с pretty-именами (не с каноническими);
- проверить, что тег указывает на закоммиченный main, и синхронизировать
  live-копию.

## 8. Известные грабли

- Корневой VERSION был 0.12 при core/config 0.13 — release_publish сравнивает
  оба; уже исправлено. Перепроверять оба файла и манифест.
- Не собирать заново после sign_release: хеши в release.json разойдутся.
- EXE-zip > 20 MB не отдаётся jsDelivr (portable/lite — отдаются); не обещать
  зеркало для Full.
- Не добавлять канонические дубли на релиз (политика с 0.11).
- Не обещать «фикс YouTube» в нотах: wssize/QUIC — opt-in диагностика и
  обход для конкретных сетей, а не универсальное исправление.
- release_publish проверяет комплектность draft до publish; при расхождении
  draft остаётся, publish не выполняется.
