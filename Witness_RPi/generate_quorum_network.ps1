$ErrorActionPreference = "Stop"
$baseDir = "$PSScriptRoot\quorum_network"

Write-Host "Starting GoQuorum Network Generation"
Write-Host "---------------------------------------------"
# This script provisions the decentralized blockchain network.
# It uses the Istanbul BFT (IBFT) consensus mechanism which aligns well
# with the Nature article's requirements for deterministic finality Byzantine fault-tolerance.

if (Test-Path $baseDir) {
    Write-Host "Cleaning up old network folder..."
    Remove-Item -Recurse -Force $baseDir
}
New-Item -ItemType Directory -Path $baseDir | Out-Null

# 1. Generate keys and genesis
Write-Host "Pulling istanbul-tools and generating 4 node identities with IBFT consensus..."
$output = docker run --rm --entrypoint istanbul chainstack/istanbul-tools setup --num 4 --nodes --quorum --verbose

# The output from the container splits the data into plain text headers. We will parse it.
$genesisJsonStr = ($output -join "`n") -split 'genesis\.json' | Select-Object -Last 1
$staticNodesStr = ($output -join "`n") -split 'static-nodes\.json' | Select-Object -Last 1
$staticNodesStr = ($staticNodesStr -split 'genesis\.json')[0]

# Extract Nodekeys and Enodes using regex
$validatorsStr = ($output -join "`n") -split 'validators' | Select-Object -Last 1
$validatorsStr = ($validatorsStr -split 'static-nodes\.json')[0]
$validatorsMatch = [regex]::Matches($validatorsStr, '\{[\s\S]*?\}')

Write-Host "Mapping cryptographic identities to RPi Mesh IPs (10.0.0.1 - 10.0.0.4) and generating node folders..."

$staticNodesList = @()

for ($i = 0; $i -lt 4; $i++) {
    $nodeNum = $i + 1
    $nodeDir = "$baseDir\node$nodeNum"
    $gethDir = "$nodeDir\geth"
    $ip = "10.0.0.$nodeNum"
    
    New-Item -ItemType Directory -Path $gethDir | Out-Null
    
    # Parse the validator's JSON block
    $valObj = $validatorsMatch[$i].Value | ConvertFrom-Json
    
    # Save the private nodekey
    Set-Content -Path "$gethDir\nodekey" -Value $valObj.Nodekey -NoNewline
    
    # Take the Enode address and inject the static IP
    $enode = $valObj.NodeInfo -replace "@0\.0\.0\.0", "@$ip" -replace "@127\.0\.0\.1", "@$ip"
    $staticNodesList += $enode
    
    Write-Host "   - Node $nodeNum created and mapped to $ip"
}

# Write the final static-nodes arrays safely
# This enforces the flat, strict mesh topology required by the project
# ensuring all 4 witnesses connect to each other instantly on boot.

# Create static-nodes.json for compatibility
$staticNodesList | ConvertTo-Json -Depth 10 | Set-Content "$baseDir\static-nodes.json"

# Create static-nodes.toml for GoQuorum (resolves deprecation warning)
$tomlContent = "[Node.P2P]`nStaticNodes = [`n"
foreach ($node in $staticNodesList) {
    $tomlContent += "    `"$node`",`n"
}
$tomlContent += "]`n"
$tomlContent | Set-Content "$baseDir\static-nodes.toml"

$genesisJsonStr | Set-Content "$baseDir\genesis.json"

Write-Host "Duplicating shared state to all nodes..."
for ($i = 0; $i -lt 4; $i++) {
    $nodeNum = $i + 1
    $nodeDir = "$baseDir\node$nodeNum"
    Copy-Item "$baseDir\genesis.json" -Destination $nodeDir
    Copy-Item "$baseDir\static-nodes.json" -Destination $nodeDir
    Copy-Item "$baseDir\static-nodes.toml" -Destination $nodeDir
}

Write-Host "---------------------------------------------"
Write-Host "GoQuorum Network Generation Complete!"
Write-Host "The blockchain network has been generated inside: rpi_setup\quorum_network"
