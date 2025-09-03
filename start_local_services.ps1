#!/usr/bin/env powershell
# Audio Storage System - Local Services Startup Script
# Starts MinIO and MongoDB services for audio processing

Write-Host "Starting Audio Storage System Services..." -ForegroundColor Green

# Configuration
$SCRIPT_DIR = Split-Path -Parent $MyInvocation.MyCommand.Path
$MINIO_DIR = Join-Path $SCRIPT_DIR "local_services"
$MINIO_EXE = Join-Path $MINIO_DIR "minio.exe"
$MINIO_DATA_DIR = Join-Path $MINIO_DIR "minio-data"
$MONGODB_DIR = Join-Path $SCRIPT_DIR "local_services\mongodb"
$MONGODB_DATA_DIR = Join-Path $MONGODB_DIR "data"
$MONGODB_LOG_DIR = Join-Path $MONGODB_DIR "logs"

# Create necessary directories
if (!(Test-Path $MINIO_DATA_DIR)) {
    New-Item -ItemType Directory -Path $MINIO_DATA_DIR -Force | Out-Null
    Write-Host "Created MinIO data directory: $MINIO_DATA_DIR" -ForegroundColor Yellow
}

if (!(Test-Path $MONGODB_DATA_DIR)) {
    New-Item -ItemType Directory -Path $MONGODB_DATA_DIR -Force | Out-Null
    Write-Host "Created MongoDB data directory: $MONGODB_DATA_DIR" -ForegroundColor Yellow
}

if (!(Test-Path $MONGODB_LOG_DIR)) {
    New-Item -ItemType Directory -Path $MONGODB_LOG_DIR -Force | Out-Null
    Write-Host "Created MongoDB log directory: $MONGODB_LOG_DIR" -ForegroundColor Yellow
}

# Function to check if port is in use
function Test-Port {
    param([int]$Port)
    try {
        $connection = New-Object System.Net.Sockets.TcpClient
        $connection.Connect("localhost", $Port)
        $connection.Close()
        return $true
    } catch {
        return $false
    }
}

# Start MinIO
Write-Host "\nStarting MinIO Object Storage..." -ForegroundColor Cyan
if (Test-Path $MINIO_EXE) {
    if (Test-Port 9000) {
        Write-Host "MinIO is already running on port 9000" -ForegroundColor Yellow
    } else {
        Write-Host "Starting MinIO server..." -ForegroundColor Green
        $env:MINIO_ROOT_USER = "minioadmin"
        $env:MINIO_ROOT_PASSWORD = "minioadmin123"
        
        Start-Process -FilePath $MINIO_EXE -ArgumentList "server", $MINIO_DATA_DIR, "--console-address", ":9001" -WindowStyle Minimized
        
        # Wait for MinIO to start
        $timeout = 30
        $elapsed = 0
        while (!(Test-Port 9000) -and $elapsed -lt $timeout) {
            Start-Sleep -Seconds 1
            $elapsed++
            Write-Host "." -NoNewline
        }
        
        if (Test-Port 9000) {
            Write-Host "\nMinIO started successfully!" -ForegroundColor Green
            Write-Host "MinIO Console: http://localhost:9001" -ForegroundColor Cyan
            Write-Host "MinIO API: http://localhost:9000" -ForegroundColor Cyan
            Write-Host "Username: minioadmin" -ForegroundColor Gray
            Write-Host "Password: minioadmin123" -ForegroundColor Gray
        } else {
            Write-Host "\nFailed to start MinIO within timeout period" -ForegroundColor Red
        }
    }
} else {
    Write-Host "MinIO executable not found at: $MINIO_EXE" -ForegroundColor Red
    Write-Host "Please ensure MinIO is installed in the local_services directory" -ForegroundColor Yellow
}

# Start MongoDB
Write-Host "\nStarting MongoDB Database..." -ForegroundColor Cyan

# Check if MongoDB is installed system-wide
$mongoInstalled = $false
try {
    $mongoVersion = & mongod --version 2>$null
    if ($LASTEXITCODE -eq 0) {
        $mongoInstalled = $true
        Write-Host "Found system MongoDB installation" -ForegroundColor Green
    }
} catch {
    # MongoDB not found in PATH
}

if ($mongoInstalled) {
    if (Test-Port 27017) {
        Write-Host "MongoDB is already running on port 27017" -ForegroundColor Yellow
    } else {
        Write-Host "Starting MongoDB server..." -ForegroundColor Green
        $mongoLogFile = Join-Path $MONGODB_LOG_DIR "mongodb.log"
        Start-Process -FilePath "mongod" -ArgumentList "--dbpath", $MONGODB_DATA_DIR, "--logpath", $mongoLogFile, "--logappend" -WindowStyle Minimized
        
        # Wait for MongoDB to start
        $timeout = 30
        $elapsed = 0
        while (!(Test-Port 27017) -and $elapsed -lt $timeout) {
            Start-Sleep -Seconds 1
            $elapsed++
            Write-Host "." -NoNewline
        }
        
        if (Test-Port 27017) {
            Write-Host "\nMongoDB started successfully!" -ForegroundColor Green
            Write-Host "MongoDB URI: mongodb://localhost:27017" -ForegroundColor Cyan
        } else {
            Write-Host "\nFailed to start MongoDB within timeout period" -ForegroundColor Red
        }
    }
} else {
    Write-Host "MongoDB not found in system PATH" -ForegroundColor Red
    Write-Host "Please install MongoDB manually:" -ForegroundColor Yellow
    Write-Host "1. Download MongoDB Community Server from: https://www.mongodb.com/try/download/community" -ForegroundColor Gray
    Write-Host "2. Install and add to PATH, or" -ForegroundColor Gray
    Write-Host "3. Extract portable version to: $MONGODB_DIR" -ForegroundColor Gray
    Write-Host "\nThe system will continue with MinIO-only mode" -ForegroundColor Yellow
}

Write-Host "\n" + "="*60 -ForegroundColor Green
Write-Host "Audio Storage System Services Status:" -ForegroundColor Green
Write-Host "MinIO (Object Storage): " -NoNewline
if (Test-Port 9000) {
    Write-Host "RUNNING" -ForegroundColor Green
    Write-Host "  - API: http://localhost:9000"
    Write-Host "  - Console: http://localhost:9001"
} else {
    Write-Host "STOPPED" -ForegroundColor Red
}

Write-Host "MongoDB (Metadata): " -NoNewline
if (Test-Port 27017) {
    Write-Host "RUNNING" -ForegroundColor Green
    Write-Host "  - URI: mongodb://localhost:27017"
} else {
    Write-Host "STOPPED" -ForegroundColor Red
}
Write-Host "="*60 -ForegroundColor Green

Write-Host "\nPress any key to exit..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")