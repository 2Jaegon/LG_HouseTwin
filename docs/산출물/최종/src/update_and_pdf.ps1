# Update the TOC with Word, save the docx, and export a PDF next to it.
# powershell -NoProfile -ExecutionPolicy Bypass -File update_and_pdf.ps1 <in.docx> <out.pdf>
# (keep this file ASCII: Windows PowerShell 5.1 reads BOM-less scripts as the ANSI code page)
param([string]$in, [string]$out)
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {
  $d = $w.Documents.Open($in, $false, $false)
  $d.Repaginate()
  foreach ($t in $d.TablesOfContents) { $t.Update() | Out-Null }
  $d.Repaginate()
  foreach ($t in $d.TablesOfContents) { $t.UpdatePageNumbers() | Out-Null }
  $d.Save()
  # 17 = PDF, 1 = bookmarks from headings
  $d.ExportAsFixedFormat($out, 17, $false, 0, 0, 1, 1, 0, $true, $true, 1, $true, $true, $false)
  Write-Output ("pages=" + $d.ComputeStatistics(2))
  $d.Close(0)
} finally { $w.Quit() }
