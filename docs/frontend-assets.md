# Локальные ресурсы интерфейса

Mini App и административная панель получают JavaScript, CSS и шрифты с домена приложения. `AssetBundle` включает содержимое файлов в версию URL. HTML не кешируется, а версионированные ресурсы могут кешироваться длительно. Ссылки на Telegram в интерфейсе открываются по действию пользователя.

## Telegram SDK

Файл `fronted/miniapp/telegram-web-app.js` взят из [официального репозитория Telegram](https://github.com/TelegramMessenger/TGMiniAppsJsSDK/tree/e086c60734519ff816c3af5cf95def3edd7d12fc) под лицензией MIT. Лицензия хранится в `fronted/miniapp/licenses/telegram-mini-app-sdk-MIT.txt`. Исходный SHA-256 загруженного файла — `fd5e505fa90dba9312fdc2fa679f5e340c2f38a7fddbf1db8b53b26b32139159`.

Локальные изменения удаляют вывод содержимого событий в консоль и исправляют вызов открытия Telegram-ссылок. Модуль `telegram-compat.js` отдельно добавляет используемые приложением события Safe Area, fullscreen и цвет нижней панели через Telegram bridge. Старые версии Telegram продолжают использовать `expand()`. Подлинность `initData` проверяется сервером как прежде.

## Шрифты

Manrope и Unbounded размещены в формате WOFF2 с наборами символов из [Google Fonts](https://github.com/google/fonts). Лицензии SIL Open Font License 1.1 находятся в `fronted/miniapp/licenses/`. При обновлении файлов нужно сохранить лицензии и проверить загрузку кириллицы и латиницы в обеих панелях.
