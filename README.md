# ДЗ2 · Iris в Kubernetes

Рабочая ветка hw2. Ветка main и тег latest относятся к ДЗ1. Образы hw2-v1 и hw2-v2 наследуют сервис с экспортированной моделью brjapon/iris-dt из образа ДЗ1 с полным тегом коммита f2d929c6f840a19a617c381ab257b9d6ca63e4ba. Версии возвращают соответственно ["1"] и ["2"] в поле versions. Для нового релиза используйте новый тег.

## Публикация

Из каталога hw2 выполните git push -u origin hw2. В Actions проверьте Kubernetes HW2. Сборка публикует только два тега hw2, затем запускает одноразовый kind с тестами DNS, HTTP, Redis, обновления, отката, ConfigMap и восстановления Pod. Публикация предшествует тесту в kind. Проверка изменения размера HPA выполняется скриптом курса, а не smoke.sh.

## Локальный кластер и проверка

В Docker Desktop включите Kubernetes, выберите один узел и дождитесь запуска. Для локального теста нужен отдельный кластер с динамическим StorageClass по умолчанию. ReadWriteOnce разрешает нескольким Pod на одном узле использовать один диск. Многоузловая установка без совместной привязки Pod потребует хранилища ReadWriteMany.

Команды для PowerShell в каталоге проекта:

```powershell
kubectl config use-context docker-desktop
kubectl get nodes
kubectl get storageclass
kubectl auth can-i '*' '*' --all-namespaces
kubectl top nodes
```

Если метрики недоступны, проверьте kubectl get apiservice v1beta1.metrics.k8s.io. Для Kubernetes 1.31+ при отсутствии Metrics Server в локальном docker-desktop можно установить его и подождать сбора метрик:

```powershell
kubectl --context docker-desktop apply -f https://github.com/kubernetes-sigs/metrics-server/releases/download/v0.8.0/components.yaml
kubectl --context docker-desktop -n kube-system rollout status deployment/metrics-server --timeout=120s
kubectl --context docker-desktop top nodes
```

Если метрики не появились, изучите kubectl -n kube-system logs deployment/metrics-server. Проверяйте контекст перед любыми операциями с правами администратора. Используйте доверенный экземпляр скрипта курса.

Для проверки во временном namespace после публикации обоих образов:

```powershell
.\verify.ps1
# Эквивалентная команда после проверки контекста и метрик
& "$HOME\Downloads\hw2-windows-amd64.exe" -manifests -no-upload
```

Достаточно одной команды. Ручное развёртывание до запуска скрипта не требуется. Для официальной отправки только по решению студента уберите -no-upload. Служебные файлы проверки и результаты с персональными данными не коммитьте.

## Ручная демонстрация

```powershell
kubectl create namespace iris-demo
kubectl -n iris-demo apply -f k8s/
kubectl -n iris-demo wait --for=condition=complete job/model-download --timeout=150s
kubectl -n iris-demo rollout status deployment/inference
kubectl -n iris-demo get pods,svc,pvc,hpa
kubectl -n iris-demo port-forward svc/inference 8080:8080
```

Во втором окне из каталога hw2:

```powershell
Invoke-RestMethod http://localhost:8080/v2/models/iris
Invoke-RestMethod http://localhost:8080/v2/models/iris/infer -Method Post -ContentType application/json -InFile request.json | ConvertTo-Json -Depth 8
```

Ожидается class_id [0]. Порядок четырёх признаков в сантиметрах — длина и ширина чашелистика, длина и ширина лепестка. Вход FP32 [1,4], выход INT64 [1]. MODEL_NAME задаёт имя модели в URL и метаданных. После изменения ConfigMap сделайте rollout restart deployment/inference и заново откройте port-forward.

Job атомарно копирует экспорт модели из фиксированного образа в /data/tree.json, только если файла ещё нет. Обе реплики читают исключительно MODEL_PATH с PVC, смонтированного readOnly. До загрузки файла HTTP-сервер не стартует. При перезапуске Pod Job не повторяется. Запрос ресурсов на реплику 50m CPU и 96Mi, предел 500m и 256Mi. HPA поддерживает 2–3 реплики при целевой загрузке 60% от CPU request, окно снижения 30 секунд.

## Обновление и откат

```powershell
kubectl -n iris-demo set image deployment/inference inference=ghcr.io/vadimdzitiev/mlops-hw1:hw2-v2
kubectl -n iris-demo rollout status deployment/inference
kubectl -n iris-demo exec deployment/inference -- python -c "import urllib.request as u; print(u.urlopen('http://localhost:8080/v2/models/iris').read())"
kubectl -n iris-demo rollout undo deployment/inference
kubectl -n iris-demo rollout status deployment/inference
kubectl -n iris-demo exec deployment/inference -- python -c "import urllib.request as u; print(u.urlopen('http://localhost:8080/v2/models/iris').read())"
```

## База признаков

Для проверки курса временный Redis предоставляет проверяющий скрипт. DB_HOST и DB_PASSWORD заданы ссылками на Secret inference-db. local-demo-only — открытая тестовая заглушка без доступа к внешним системам. Сервис выполняет AUTH и GET iris:demo на каждый запрос с parameters.use_db=true. При недоступности базы возвращается 503. Обычные запросы независимы от Redis.

Для ручного теста в iris-demo при работающем port-forward:

```powershell
kubectl -n iris-demo run hw2-check-redis --image=redis:7.4.2-alpine --port=6379 --expose --restart=Never --command -- redis-server --requirepass local-demo-only
kubectl -n iris-demo wait --for=condition=Ready pod/hw2-check-redis --timeout=90s
foreach ($row in '[5.1,3.5,1.4,0.2]','[6.5,3.0,5.8,2.2]') {
  kubectl -n iris-demo exec hw2-check-redis -- env REDISCLI_AUTH=local-demo-only redis-cli SET iris:demo $row
  Invoke-RestMethod http://localhost:8080/v2/models/iris/infer -Method Post -ContentType application/json -InFile db.json | ConvertTo-Json -Depth 8
}
```

Один и тот же db.json должен дать [0], затем [2]. Файлы check.yaml, request.json, db.json находятся в корне. Для очистки только собственного временного стенда остановите port-forward и удалите созданный namespace iris-demo. Это также удалит его PVC.

## Тест без Kubernetes

Для test_local.py нужны Python, FastAPI, httpx, PyYAML и tree.json в текущем каталоге. Файл модели можно извлечь из образа ДЗ1 через docker create и docker cp из /service/tree.json. Тест использует временный файл и имитацию Redis. Файл REPORT.md из ветки main относится к ДЗ1.
