#!/usr/bin/env bash
set -euo pipefail
kubectl apply -f k8s/
kubectl wait --for=condition=complete job/model-download --timeout=150s
wait_ready() {
  kubectl rollout status deployment/inference --timeout=180s
  kubectl wait --for=condition=Ready pod -l app=inference --timeout=120s
}
wait_ready
kubectl run dns-test --image=busybox:1.37 --restart=Never --rm -i --command -- wget -qO- http://inference:8080/v2/models/iris
kubectl port-forward svc/inference 8080:8080 &
pf=$!
trap 'kill "$pf" 2>/dev/null || true' EXIT
curl -fsS --retry 10 --retry-connrefused http://127.0.0.1:8080/v2/health/ready
python3 check.py
kubectl run hw2-check-redis --image=redis:7.4.2-alpine --port=6379 --expose --restart=Never --command -- redis-server --requirepass local-demo-only
kubectl wait --for=condition=Ready pod/hw2-check-redis --timeout=90s
for class in 0 2; do
  row='[5.1,3.5,1.4,0.2]'
  if [ "$class" = 2 ]; then row='[6.5,3.0,5.8,2.2]'; fi
  kubectl exec hw2-check-redis -- env REDISCLI_AUTH=local-demo-only redis-cli SET iris:demo "$row" | grep -q OK
  curl -fsS --retry 8 --retry-delay 2 -H 'Content-Type: application/json' --data-binary @db.json http://127.0.0.1:8080/v2/models/iris/infer -o /tmp/result.json
  python3 -c "import json; assert json.load(open('/tmp/result.json'))['outputs'][0]['data']==[$class]"
done
kill "$pf"
trap - EXIT
verify() {
  kubectl exec deployment/inference -- python -c "import json,urllib.request as u; m=json.load(u.urlopen('http://localhost:8080/v2/models/$1')); assert m['name']=='$1' and m['versions']==['$2'],m"
}
kubectl set image deployment/inference inference="$IMAGE:hw2-v2"
wait_ready
verify iris 2
kubectl rollout undo deployment/inference
wait_ready
verify iris 1
kubectl patch configmap inference-config --type merge -p '{"data":{"MODEL_NAME":"renamed"}}'
kubectl rollout restart deployment/inference
wait_ready
verify renamed 1
kubectl delete pod "$(kubectl get pod -l app=inference -o jsonpath='{.items[0].metadata.name}')"
wait_ready
verify renamed 1
