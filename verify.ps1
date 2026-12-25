$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$checker = Join-Path $HOME 'Downloads\hw2-windows-amd64.exe'
$ctx = kubectl config current-context
if ($ctx -ne 'docker-desktop') { throw 'Select the local docker-desktop context first.' }
kubectl get nodes
if ($LASTEXITCODE) { throw 'Cluster unavailable' }
kubectl auth can-i '*' '*' --all-namespaces
if ($LASTEXITCODE) { throw 'Cluster admin required' }
kubectl get storageclass
kubectl top nodes
if ($LASTEXITCODE) { throw 'Metrics API unavailable. See README.md' }
& $checker -manifests -no-upload
exit $LASTEXITCODE
