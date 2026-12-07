$ErrorActionPreference='Stop'
$purifierRoot=Resolve-Path (Join-Path $PSScriptRoot '../..')
$editorRoot=Join-Path $purifierRoot 'tmp/water-editor-v8'
if (-not (Test-Path (Join-Path $editorRoot 'dist/index.html'))) { throw 'Run prepare_editor_v8.py first' }
$env:HOUSETWIN_BASE=$editorRoot
$env:HOUSETWIN_WATER_OVERLAY=Join-Path $editorRoot 'dist'
$env:HOUSETWIN_WATER_REQUEST_LOG=Join-Path $purifierRoot 'docs/water/editor-requests-v8.jsonl'
$python=Join-Path $purifierRoot '../housetwin-redesign/.venv-local/Scripts/python.exe'
& $python (Join-Path $PSScriptRoot 'serve_sync.py')
