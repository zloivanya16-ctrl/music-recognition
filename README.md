# Music Recognition

Голосовое управление музыкой в Windows. Короткие команды работают с активной медиасессией, а русскую речь приложение распознаёт локально через Vosk.

| Что сказать | Действие |
| --- | --- |
| **Дальше** / **Назад** | Следующий или предыдущий трек |
| **Пауза** / **Продолжи** | Приостановить или возобновить воспроизведение |
| **Что играет** | Озвучить название и исполнителя, когда плеер передаёт их Windows |
| **Любой плеер** | Вернуться к автоматическому выбору источника |

<p align="center">
  <img src="docs/window.png" width="500" alt="Окно Music Recognition с активным плеером, медиакнопками и переключателем микрофона">
</p>

## Запуск

Скачай [MusicRecognition.exe](https://github.com/zloivanya16-ctrl/music-recognition/releases/latest/download/MusicRecognition.exe), запусти его на Windows 10 или 11 x64 и включи переключатель **Слушать**. В окне можно выбрать плеер, посмотреть текущий трек и проверить, какой микрофон подключён. Кнопка закрытия убирает окно в область уведомлений. Двойной щелчок по значку возвращает окно, а команда **Quit** в его меню завершает приложение.

Кнопки **Назад**, **Дальше** и **Играть** используют медиакоманды Windows. Доступность пропуска и отображение трека зависят от плеера. Поиск песен, коллекции и «Моя волна» используют специальные интеграции Spotify и Яндекс Музыки.

Микрофон можно выключить из окна или из меню значка. Распознавание речи и основные медиакоманды работают локально. Журнал команд сохраняется в %LOCALAPPDATA%\MusicRecognition. Функции поиска в музыкальных сервисах используют интернет.

## Исходный код

- [app.py](app.py) — распознавание команд и управление медиасессиями Windows.
- [desktop.py](desktop.py) — окно приложения и управление из области уведомлений.
- [MusicRecognition.spec](MusicRecognition.spec) — сборка переносимого файла MusicRecognition.exe.

[Скачать исходники версии 1.0.0 в ZIP](https://github.com/zloivanya16-ctrl/music-recognition/archive/refs/tags/v1.0.0.zip)

## Сборка из исходников

Нужны Windows x64 и Python 3.12. Скачай [русскую модель Vosk](https://alphacephei.com/vosk/models/vosk-model-small-ru-0.22.zip) и распакуй папку `vosk-model-small-ru-0.22` рядом с `app.py`.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe desktop.py
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm MusicRecognition.spec
```

Готовый файл `dist/MusicRecognition.exe` включает Python и модель и запускается без установки. Для публикации в GitHub Releases приложи этот файл и контрольную сумму SHA-256. [Сторонние компоненты](THIRD_PARTY_NOTICES.md)
