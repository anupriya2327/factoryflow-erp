# Record and render the FactoryFlow demo video on Windows.
# Prerequisites: FFmpeg on PATH (winget install Gyan.FFmpeg), Python venv with requirements, and
# `python -m playwright install chromium`. Start the app first (.\start.ps1) in another window.
param([switch]$NoAudio, [switch]$EncodeOnly, [string]$Base = "http://127.0.0.1:8000")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
foreach ($t in "ffmpeg", "ffprobe") {
  if (-not (Get-Command $t -ErrorAction SilentlyContinue)) {
    Write-Host "$t not found. Install with:  winget install Gyan.FFmpeg   (then reopen PowerShell)"; exit 2
  }
}
$args = @("scripts\record_demo.py", "--base", $Base)
if ($NoAudio) { $args += "--no-audio" }      # narration uses Windows System.Speech otherwise
if ($EncodeOnly) { $args += "--encode-only" } # re-encode from demo\raw + demo\work
& .\.venv\Scripts\python @args
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
ffprobe -v error -show_entries format=duration:stream=codec_name,width,height,r_frame_rate -of compact demo\FactoryFlow_Demo.mp4
