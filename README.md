# Iris • Open Inference Protocol v2

Сервис классифицирует цветок по четырём измерениям в сантиметрах. Порядок признаков — длина и ширина чашелистика, длина и ширина лепестка. Индексы классов 0, 1, 2 соответствуют setosa, versicolor, virginica.

[Модель brjapon/iris-dt](https://huggingface.co/brjapon/iris-dt) · [REST API](https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_rest.md)

## Запуск в PowerShell

Запустить Docker Desktop с Linux containers. В каталоге с Dockerfile выполнить

```powershell
docker build -t hw1-iris .
docker run --rm -d --name iris --cpus=2 --memory=1g -p 8080:8080 hw1-iris
Invoke-RestMethod http://localhost:8080/v2/models/iris
$body = '{"id":"42","inputs":[{"name":"features","shape":[1,4],"datatype":"FP32","data":[5.1,3.5,1.4,0.2]}]}'
Invoke-RestMethod http://localhost:8080/v2/models/iris/infer -Method Post -ContentType application/json -Body $body | ConvertTo-Json -Depth 8
python check.py
docker image inspect hw1-iris --format '{{.Size}}'
docker stop iris
```

GET /v2 возвращает сведения о сервере. GET /v2/health/live и /v2/health/ready проверяют доступность. Для /v2/models/iris и /v2/models/iris/versions/1 доступны GET метаданных, GET /ready и POST /infer. Сигнатура фиксирована для одного цветка. Ответ содержит class_id INT64 [1]. Пример выше должен вернуть [0]. Поддерживается JSON без расширений. Лимит тела 64 КиБ.

## Устройство образа

При сборке export.py получает список файлов Hugging Face и загружает joblib из конкретной ревизии текущего main. URL сохраняется в tree.json. Повторная сборка без кеша может получить новую версию. Joblib может выполнять код, поэтому проверяйте источник. Преобразование выполняется без сети и без root в промежуточном слое. Скрипт проверяет совпадение классов на 150 объектах Iris. Финальный образ получает только JSON с узлами и app.py. В нём установлены FastAPI, Uvicorn и их транзитивные зависимости. Для обхода дерева достаточно стандартной библиотеки. Вход округляется до FP32 перед сравнением с порогами. Во время запуска сеть для загрузки модели не нужна.

## Публикация

Создайте пустой репозиторий GitHub. Из распакованного каталога, заменив OWNER и REPO, выполните

```powershell
git init -b main
git add .
git commit -m "Serve Iris via Open Inference Protocol v2"
git remote add origin https://github.com/OWNER/REPO.git
git push -u origin main
```

В Actions откройте Test and publish. Задание проверяет размер без сжатия (< 1 000 000 000 байт), запуск без сети, контракт и нагрузку. После успешных тестов в main оно публикует latest и тег коммита через GITHUB_TOKEN. Если первая анонимная загрузка завершается ошибкой, откройте профиль GitHub → Packages → пакет → Package settings → Change visibility → Public и перезапустите workflow. Проверьте анонимный pull в конце задания. Для сдачи укажите ghcr.io/owner/repo:latest в нижнем регистре, порт 8080 и имя iris. Результаты HTTP-теста возьмите из Summary. До успешного прогона размер, SBOM, доступность артефакта HF и публикация не подтверждены.
