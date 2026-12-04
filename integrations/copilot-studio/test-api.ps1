param([Parameter(Mandatory)][uri]$Origin)

$ErrorActionPreference = 'Stop'
$api = [uri]::new($Origin, '/api/v1/')
$spec = Invoke-RestMethod -Uri ([uri]::new($api, 'openapi.json')) -TimeoutSec 30
foreach ($operation in 'search_catalog', 'read_part', 'read_feature', 'search_knowledge') {
    $path = "/api/v1/copilot/$operation"
    if (!$spec.paths.$path.get) {
        throw "El servidor $Origin no publica GET $path. Comprueba la version del backend y el destino del proxy."
    }
}

$status = $null
$challenge = $null
try {
    $reply = Invoke-WebRequest -UseBasicParsing -Uri ([uri]::new($api, 'copilot/search_catalog?query=prueba')) -TimeoutSec 30
    $status = [int]$reply.StatusCode
} catch {
    $reply = $_.Exception.Response
    if (!$reply) { throw }
    $status = [int]$reply.StatusCode
    # Windows PowerShell returns an HttpWebResponse, PowerShell 7 an HttpResponseMessage.
    if ($reply -is [System.Net.HttpWebResponse]) {
        $challenge = $reply.Headers['WWW-Authenticate']
    } else {
        $challenge = [string]$reply.Headers.WwwAuthenticate
    }
}
if ($status -ne 401 -or $challenge -notmatch '\bBearer\b') {
    throw "La consulta anonima devolvio HTTP $status. Se esperaba 401 con WWW-Authenticate Bearer."
}
Write-Host "API de Copilot verificada en $Origin (cuatro lecturas y autenticacion Bearer)."
