# -*- coding: utf-8 -*-
<#
.SYNOPSIS
    构建「AI直播」(AIzb) Windows 独立可执行包、绿色免安装 ZIP 与 Inno Setup 标准安装包。
.PARAMETER Variant
    "dml" (通用版 DirectML+CPU), "cuda" (NVIDIA CUDA 12+CPU), 或 "all"
.PARAMETER PythonExe
    指定用于打包的 Python 解释器（若未传则按 Variant 自动选择 .venv-dml 或 .venv-cuda）
.PARAMETER SkipInstaller
    跳过 Inno Setup 安装包生成
#>
param(
    [ValidateSet("dml", "cuda", "all")]
    [string]$Variant = "all",
    [string]$PythonExe = "",
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DistRoot = Join-Path $Root "dist"
$BuildRoot = Join-Path $Root "build"
New-Item -ItemType Directory -Force -Path $DistRoot | Out-Null

function Resolve-FFmpegPair {
    function Find-RealBinary([string]$ExeName) {
        $minBytes = 5MB
        $cmd = Get-Command $ExeName -ErrorAction SilentlyContinue
        if ($cmd -and $cmd.Source -and (Test-Path $cmd.Source)) {
            $item = Get-Item $cmd.Source -ErrorAction SilentlyContinue
            if ($item -and $item.Length -gt $minBytes -and $item.FullName -notmatch '\\chocolatey\\bin\\') {
                return $item.FullName
            }
        }
        $searchRoots = @()
        $searchRoots += Get-ChildItem "C:\ProgramData\chocolatey\lib\ffmpeg*\tools" -Directory -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName }
        if (Test-Path "C:\ffmpeg") { $searchRoots += "C:\ffmpeg" }
        $winget = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages"
        if (Test-Path $winget) { $searchRoots += $winget }
        foreach ($r in $searchRoots) {
            $found = Get-ChildItem -Path $r -Filter $ExeName -Recurse -ErrorAction SilentlyContinue |
                Where-Object { $_.Length -gt $minBytes -and $_.FullName -notmatch '\\chocolatey\\bin\\' } |
                Sort-Object Length -Descending |
                Select-Object -First 1
            if ($found) { return $found.FullName }
        }
        return $null
    }

    $ffPath = Find-RealBinary "ffmpeg.exe"
    $fpPath = $null
    if ($ffPath) {
        $sibling = Join-Path (Split-Path $ffPath) "ffprobe.exe"
        if ((Test-Path $sibling) -and (Get-Item $sibling).Length -gt 5MB) {
            $fpPath = $sibling
        }
    }
    if (-not $fpPath) {
        $fpPath = Find-RealBinary "ffprobe.exe"
    }
    return @{ ffmpeg = $ffPath; ffprobe = $fpPath }
}

function Build-OneVariant([string]$VarKey) {
    $isCuda = ($VarKey -eq "cuda")
    $label = if ($isCuda) { "NVIDIA-CUDA" } else { "DirectML" }
    $venvName = if ($isCuda) { ".venv-cuda" } else { ".venv-dml" }
    $py = if ($PythonExe) { $PythonExe } else { Join-Path $Root "$venvName\Scripts\python.exe" }
    if (-not (Test-Path $py)) {
        throw "未找到 Python 解释器: $py"
    }

    Write-Host "=== [Build Windows] 开始构建 $label 版本 (Python: $py) ==="

    # 校验期望的 ONNX Runtime 后端确实存在
    $expectedProv = if ($isCuda) { "CUDAExecutionProvider" } else { "DmlExecutionProvider" }
    & $py -c "import onnxruntime as ort; p=ort.get_available_providers(); print('Providers:', p); assert '$expectedProv' in p, f'Missing $expectedProv in {p}'"
    if ($LASTEXITCODE -ne 0) { throw "ONNX Runtime 后端校验失败 ($label)" }

    # 准备运行时二进制暂存目录 (ffmpeg + ffprobe + CUDA DLLs)
    $stageDir = Join-Path $BuildRoot "bin_stage_$VarKey"
    if (Test-Path $stageDir) { Remove-Item -Recurse -Force $stageDir }
    New-Item -ItemType Directory -Force -Path $stageDir | Out-Null

    $ffPair = Resolve-FFmpegPair
    if ($ffPair.ffmpeg -and (Test-Path $ffPair.ffmpeg)) {
        $stagedFf = Join-Path $stageDir "ffmpeg.exe"
        Copy-Item $ffPair.ffmpeg $stagedFf -Force
        if ((Get-Item $stagedFf).Length -le 5MB) {
            throw "暂存的 ffmpeg.exe 体积异常（疑似 shim 占位文件）: $($ffPair.ffmpeg)"
        }
        Write-Host "已内置 ffmpeg.exe: $($ffPair.ffmpeg)"
    } else {
        Write-Warning "未检测到有效 ffmpeg.exe，安装包将依赖系统 PATH 中的 FFmpeg。"
    }
    if (-not $isCuda -and $ffPair.ffprobe -and (Test-Path $ffPair.ffprobe)) {
        Copy-Item $ffPair.ffprobe (Join-Path $stageDir "ffprobe.exe") -Force
        Write-Host "已内置 ffprobe.exe: $($ffPair.ffprobe)"
    }

    if ($isCuda) {
        # 仅收集运行所需的 NVIDIA CUDA 12 / cuDNN 9 DLL，排除未使用的高冗余 alt DLL，控制包体低于 GitHub 2GiB 限制
        $sitePackages = & $py -c "import sys, os; print(os.path.join(sys.prefix, 'Lib', 'site-packages'))"
        $nvidiaDir = Join-Path $sitePackages "nvidia"
        $wantedPkgs = @("cuda_runtime", "cublas", "cudnn", "cufft", "cuda_nvrtc")
        foreach ($pkg in $wantedPkgs) {
            $binDir = Join-Path $nvidiaDir "$pkg\bin"
            if (Test-Path $binDir) {
                Get-ChildItem $binDir -Filter "*.dll" |
                    Where-Object { $_.Name -ne "nvrtc64_120_0.alt.dll" } |
                    ForEach-Object {
                        Copy-Item $_.FullName (Join-Path $stageDir $_.Name) -Force
                    }
            }
        }
        $dllCount = (Get-ChildItem $stageDir -Filter "*.dll").Count
        Write-Host "已暂存 CUDA DLL 数量: $dllCount"
    }

    $outDist = Join-Path $DistRoot $label
    $workPath = Join-Path $BuildRoot "pyi_$VarKey"
    if (Test-Path $outDist) { Remove-Item -Recurse -Force $outDist }

    $env:AIZB_VARIANT = $VarKey
    $env:AIZB_BIN_STAGE = $stageDir

    $specPath = Join-Path $Root "packaging\windows\aizb.spec"
    $builtOk = $false
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        $pyiArgs = @("-m", "PyInstaller", "--noconfirm")
        if ($attempt -eq 1) { $pyiArgs += "--clean" }
        $pyiArgs += @("--distpath", $outDist, "--workpath", $workPath, $specPath)
        & $py @pyiArgs
        if ($LASTEXITCODE -eq 0) {
            $builtOk = $true
            break
        }
        Write-Warning "PyInstaller 第 $attempt 次执行返回 $LASTEXITCODE（可能受杀软短暂文件锁定影响），等待 5 秒后重试..."
        Start-Sleep -Seconds 5
    }
    if (-not $builtOk) { throw "PyInstaller 构建失败 ($label)" }

    $appDir = Join-Path $outDist "AI直播"
    $exePath = Join-Path $appDir "AI直播.exe"
    if (-not (Test-Path $exePath)) { throw "未生成主程序: $exePath" }

    # 绿色免安装 ZIP 启用便携模式标记
    Set-Content -Path (Join-Path $appDir "portable.flag") -Value "portable=1" -Encoding UTF8

    $zipName = "AIzb-v1.0.0-Windows-$label-Portable.zip"
    $zipPath = Join-Path $DistRoot $zipName
    if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
    # 使用 Python zipfile 打包并带短暂重试，避免 Windows Defender 实时扫描刚生成的 DLL 引发文件占用报错
    & $py -c "
import os, time, zipfile
app_dir = r'$appDir'
zip_path = r'$zipPath'
for attempt in range(5):
    try:
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for root, _, files in os.walk(app_dir):
                for fn in files:
                    full = os.path.join(root, fn)
                    rel = os.path.relpath(full, app_dir)
                    zf.write(full, rel)
        break
    except PermissionError as e:
        if attempt == 4:
            raise
        print(f'文件被杀软短暂锁定，等待 3s 后重试 ({e})...')
        time.sleep(3)
"
    if ($LASTEXITCODE -ne 0) { throw "ZIP 压缩失败 ($label)" }
    Write-Host "已生成绿色免安装包: $zipPath"

    # 移除 portable.flag 后再打包标准安装程序（使安装版读写 %LOCALAPPDATA%\AIzb）
    Remove-Item (Join-Path $appDir "portable.flag") -Force -ErrorAction SilentlyContinue

    if (-not $SkipInstaller) {
        $iscc = @("C:\Program Files (x86)\Inno Setup 6\ISCC.exe", "C:\Program Files\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
        if (-not $iscc) {
            $cmd = Get-Command iscc -ErrorAction SilentlyContinue
            if ($cmd) { $iscc = $cmd.Source }
        }
        if ($iscc) {
            $setupBase = "AIzb-v1.0.0-Windows-$label-Setup"
            & $iscc "/DAppVariant=$label" "/DSourceDir=$appDir" "/DOutputDir=$DistRoot" "/DOutputBaseName=$setupBase" (Join-Path $Root "packaging\windows\aizb_installer.iss")
            if ($LASTEXITCODE -ne 0) { throw "Inno Setup 打包失败 ($label)" }
            Write-Host "已生成标准安装包: $(Join-Path $DistRoot "$setupBase.exe")"
        } else {
            Write-Warning "未找到 ISCC.exe，跳过标准安装包生成。"
        }
    }
}

if ($Variant -eq "all") {
    Build-OneVariant "dml"
    Build-OneVariant "cuda"
} else {
    Build-OneVariant $Variant
}

# 生成 SHA256SUMS.txt 并校验所有产物均低于 GitHub Releases 单文件 2GiB 上限
$sumsPath = Join-Path $DistRoot "SHA256SUMS-Windows.txt"
$lines = @()
$maxGitHubAssetBytes = [int64]2147483648
Get-ChildItem $DistRoot -File | Where-Object { $_.Extension -in @(".zip", ".exe") } | Sort-Object Name | ForEach-Object {
    if ($_.Length -ge $maxGitHubAssetBytes) {
        throw "产物超过 GitHub Releases 单文件 2GiB 限制 ($($_.Length) bytes): $($_.Name)"
    }
    $hash = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower()
    $lines += "$hash  $($_.Name)  ($([math]::Round($_.Length / 1MB, 2)) MB)"
}
$lines | Set-Content -Path $sumsPath -Encoding UTF8
Write-Host "=== SHA256SUMS-Windows.txt ==="
Get-Content $sumsPath
