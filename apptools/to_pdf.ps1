# Convert every .docx in an application folder to PDF using Word.
# Usage: powershell -File to_pdf.ps1 "C:\...\Jobs\applications\Arrows - CTO"
param([Parameter(Mandatory=$true)][string]$Folder)

$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
  Get-ChildItem -Path $Folder -Filter *.docx | ForEach-Object {
    $pdf = [System.IO.Path]::ChangeExtension($_.FullName, ".pdf")
    $doc = $word.Documents.Open($_.FullName)
    $doc.SaveAs($pdf, 17)   # 17 = wdFormatPDF
    $doc.Close($false)
    Write-Output "PDF: $($_.Name)"
  }
} finally { $word.Quit() | Out-Null }
