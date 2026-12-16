# Run after creating .venv and installing requirements.txt. No fonts are copied.
$ErrorActionPreference = 'Stop'
$target = Join-Path $PSScriptRoot '.venv\Scripts'
if (!(Test-Path -LiteralPath "$target\python.exe")) { throw 'Create .venv first.' }
$version = '1.0.3967.48'
$package = "microsoft.web.webview2.$version.nupkg"
$sdk = Join-Path $PSScriptRoot ".venv\$package"
if (!(Test-Path -LiteralPath $sdk)) {
    Invoke-WebRequest -UseBasicParsing -Uri "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$version/$package" -OutFile $sdk
}
if ((Get-FileHash -LiteralPath $sdk -Algorithm SHA256).Hash -ne 'C66357AC7F324EC9BCAFE5241706A023B4122D8C22300C31DE4B0EB220DB689E') {
    throw 'Unexpected WebView2 SDK hash.'
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead($sdk)
$loader = 'runtimes/win-x64/native/WebView2Loader.dll'
try {
    foreach ($item in @('lib/net462/Microsoft.Web.WebView2.Core.dll','lib/net462/Microsoft.Web.WebView2.WinForms.dll',$loader,'LICENSE.txt','NOTICE.txt')) {
        $file = $zip.GetEntry($item)
        $dest = if ($item -eq $loader) { $loader } elseif ($item.EndsWith('.txt')) { "licenses/WebView2-$item" } else { $file.Name }
        $path = Join-Path $target $dest
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))
        [IO.Compression.ZipFileExtensions]::ExtractToFile($file,$path,$true)
    }
} finally { $zip.Dispose() }
Copy-Item -LiteralPath "$PSScriptRoot\studio" -Destination $target -Recurse -Force
Copy-Item -Path "$PSScriptRoot\*.txt" -Destination $target -Exclude requirements.txt
Copy-Item -Path "$PSScriptRoot\licenses\*.txt" -Destination "$target\licenses"
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $csc /nologo /target:winexe /platform:x64 /codepage:65001 /optimize+ "/win32icon:$PSScriptRoot\studio.ico" "/win32manifest:$PSScriptRoot\window46.manifest" "/out:$target\SongStudio.exe" "/reference:$target\Microsoft.Web.WebView2.Core.dll" "/reference:$target\Microsoft.Web.WebView2.WinForms.dll" "$PSScriptRoot\window46.cs"
if ($LASTEXITCODE) { throw 'Window compilation failed.' }
Write-Output "$target\SongStudio.exe"
