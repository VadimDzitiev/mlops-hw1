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

Deployment feature-store запускает Redis и записывает начальное значение iris:demo. Сервис и Redis используют один пароль из Secret inference-db. DB_HOST задаёт DNS сервиса. local-demo-only предназначен только для локального теста. Проверяющий получает имя ключа DB_PASSWORD в db.keys. В db.request указан файл HTTP-запроса, db.mutate содержит команду изменения данных в контейнере Redis. В db.json сохранены параметры сценария для локального теста.

При работающем port-forward выполните в PowerShell:

```powershell
foreach ($row in '[5.1,3.5,1.4,0.2]','[6.5,3.0,5.8,2.2]') {
  kubectl -n iris-demo exec deployment/feature-store -- redis-cli SET iris:demo $row
  Invoke-RestMethod http://localhost:8080/v2/models/iris/infer -Method Post -ContentType application/json -InFile db-request.json | ConvertTo-Json -Depth 8
}
```

Ожидаемые классы — 0 и 2. При недоступной базе запрос с use_db=true получает 503. Обычный запрос request.json от базы не зависит. После демонстрации остановите port-forward и удалите только свой тестовый namespace iris-demo, если его данные больше не нужны.
