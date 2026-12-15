param([string]$ImageFile = (Join-Path $PSScriptRoot 'dist/sector9-salvage.cdi'), [string]$OutputFile='')
$ErrorActionPreference = 'Stop'
if ([IntPtr]::Size -ne 4) { throw 'Run this check with 32-bit Windows PowerShell for the 32-bit Padus CDI plugin.' }
$dcPadusDll = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'tools/imgburn/pfctoc.dll')).Path
$dcInputImage = (Resolve-Path -LiteralPath $ImageFile).Path
$dcInterop = @"
using System;
using System.Runtime.InteropServices;
public static class PadusTocReader {
  [DllImport(@"$dcPadusDll", CallingConvention=CallingConvention.Cdecl, CharSet=CharSet.Ansi, ExactSpelling=true)]
  public static extern UInt32 PfcGetToc(string image, out IntPtr toc, out UInt32 size);
  [DllImport(@"$dcPadusDll", CallingConvention=CallingConvention.Cdecl, ExactSpelling=true)]
  public static extern UInt32 PfcFreeToc(IntPtr toc);
}
"@
Add-Type -TypeDefinition $dcInterop
$dcTocPointer = [IntPtr]::Zero
$dcTocBytes = [uint32]0
$dcTocResult = [PadusTocReader]::PfcGetToc($dcInputImage, [ref]$dcTocPointer, [ref]$dcTocBytes)
if ($dcTocResult -ne 0) { throw "Padus rejected the CDI: error $dcTocResult" }
try {
    $dcSessionCount = [Runtime.InteropServices.Marshal]::ReadInt32($dcTocPointer, 0x24)
    $dcSessionsPointer = [Runtime.InteropServices.Marshal]::ReadIntPtr($dcTocPointer, 0x28)
    if ($dcSessionCount -ne 2) { throw "Expected two disc sessions; Padus reported $dcSessionCount" }
    $dcSessions = @()
    for ($dcSessionIndex = 0; $dcSessionIndex -lt $dcSessionCount; $dcSessionIndex++) {
        $dcSession = [IntPtr]::Add($dcSessionsPointer, $dcSessionIndex * 16)
        $dcTrackCount = [Runtime.InteropServices.Marshal]::ReadInt32($dcSession, 4)
        $dcTracksPointer = [Runtime.InteropServices.Marshal]::ReadIntPtr($dcSession, 8)
        $dcTracks = @()
        for ($dcTrackIndex = 0; $dcTrackIndex -lt $dcTrackCount; $dcTrackIndex++) {
            $dcTrack = [IntPtr]::Add($dcTracksPointer, $dcTrackIndex * 48)
            $dcMode = [Runtime.InteropServices.Marshal]::ReadByte($dcTrack, 15)
            $dcSectorBytes = [Runtime.InteropServices.Marshal]::ReadInt32($dcTrack, 32)
            $dcIndexCount = [Runtime.InteropServices.Marshal]::ReadInt32($dcTrack, 36)
            $dcIndexesPointer = [Runtime.InteropServices.Marshal]::ReadIntPtr($dcTrack, 40)
            $dcIndexes = @()
            for ($dcIndex = 0; $dcIndex -lt $dcIndexCount; $dcIndex++) {
                $dcIndexes += [Runtime.InteropServices.Marshal]::ReadInt32($dcIndexesPointer, $dcIndex * 4)
            }
            $dcTracks += [pscustomobject]@{ Mode = [int]$dcMode; SectorBytes = $dcSectorBytes; IndexBlocks = $dcIndexes }
        }
        $dcSessions += [pscustomobject]@{ Session = $dcSessionIndex + 1; Type = [int][Runtime.InteropServices.Marshal]::ReadByte($dcSession, 3); Tracks = $dcTracks }
    }
    if ($dcSessions[0].Tracks.Count -ne 1 -or $dcSessions[0].Tracks[0].Mode -ne 0 -or $dcSessions[1].Tracks.Count -ne 1 -or $dcSessions[1].Tracks[0].Mode -ne 2) {
        throw 'Unexpected CDI track layout reported by the burning plugin'
    }
    $dcBurnerReport = [pscustomobject]@{ Image = $dcInputImage; Reader = 'Padus PfcToc / ImgBurn CDI plugin'; Accepted = $true; SessionCount = $dcSessionCount; Sessions = $dcSessions }
    $dcBurnerJson = $dcBurnerReport | ConvertTo-Json -Depth 8
    if (-not $OutputFile) { $OutputFile=Join-Path (Split-Path $dcInputImage -Parent) 'burner-compatibility.json' }
    [IO.File]::WriteAllText($OutputFile, $dcBurnerJson)
    $dcBurnerJson
} finally {
    [void][PadusTocReader]::PfcFreeToc($dcTocPointer)
}

