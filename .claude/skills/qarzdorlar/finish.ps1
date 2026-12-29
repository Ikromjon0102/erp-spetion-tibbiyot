param([string]$Src, [string]$Out)
# 2-bosqich: tugmalar (makrossiz, havola) va kesgichlar (slicer). O'zi ochgan Excel nusxasinigina yopadi.
$ErrorActionPreference = 'Stop'
$x = New-Object -ComObject Excel.Application
$x.Visible = $false; $x.DisplayAlerts = $false
function Rgb([int]$r, [int]$g, [int]$b) { $r + 256 * $g + 65536 * $b }
function Add-NavButton($ws, $text, $target, $l, $t, $w, $h, $color) {
  $s = $ws.Shapes.AddShape(5, $l, $t, $w, $h)
  $s.Fill.ForeColor.RGB = $color; $s.Line.Visible = 0; $s.Placement = 2
  $s.TextFrame2.TextRange.Text = $text
  $f = $s.TextFrame2.TextRange.Font; $f.Size = 10.5; $f.Bold = -1; $f.Name = 'Segoe UI'; $f.Fill.ForeColor.RGB = (Rgb 255 255 255)
  $s.TextFrame2.VerticalAnchor = 3; $s.TextFrame2.TextRange.ParagraphFormat.Alignment = 2
  $s.TextFrame2.MarginLeft = 2; $s.TextFrame2.MarginRight = 2
  [void]$ws.Hyperlinks.Add($s, '', "'$target'!A1", $text)
}
function Add-Slicer($wb, $ws, $field, $l, $w, $cols, $caption) {
  $c = $wb.SlicerCaches.Add2($ws.ListObjects.Item(1), $field)
  $s = $c.Slicers.Add($ws, [Type]::Missing, ($ws.Name + '_' + $field), $caption, 0, 0, 100, 100)
  $s.NumberOfColumns = $cols; $s.RowHeight = 16
  $s.Top = $ws.Rows.Item(3).Top + 2; $s.Left = $l; $s.Width = $w; $s.Height = 86
  $s.Style = 'SlicerStyleLight1'; $s.Shape.Placement = 2
}
try {
  $wb = $x.Workbooks.Open($Src)
  $blue = Rgb 37 125 224; $grey = Rgb 105 114 128; $vio = Rgb 106 76 226; $navy2 = Rgb 45 92 145
  $d = $wb.Worksheets.Item('Dashboard')
  $btn = @(@('Umumiy ro''yxat', 'Umumiy', $navy2), @('Asosiy maktab', 'Asosiy maktab', $blue), @('Tibbiyot', 'Tibbiyot maktabi', $blue), @('O''quv markaz', 'Markaz', $blue),
    @('Bog''cha', 'Bogcha', $blue), @('Sinf va guruhlar', 'Sinflar', $vio), @('Chiqib ketganlar', 'Chiqib ketganlar', $grey))
  $l0 = $d.Range('B3').Left; $total = $d.Range('N3').Left - $l0; $gap = 6; $w = ($total - $gap * 6) / 7; $t = $d.Range('B3').Top + 7
  for ($i = 0; $i -lt 7; $i++) { Add-NavButton $d $btn[$i][0] $btn[$i][1] ($l0 + $i * ($w + $gap)) $t $w 30 $btn[$i][2] }
  foreach ($n in 'Umumiy', 'Asosiy maktab', 'Tibbiyot maktabi', 'Markaz', 'Bogcha', 'Sinflar', 'Chiqib ketganlar') {
    $ws = $wb.Worksheets.Item($n)
    Add-NavButton $ws ([string][char]0x25C4 + ' Dashboard') 'Dashboard' ($ws.Range('D1').Left + $(if ($n -eq 'Sinflar') { 430 } else { 230 })) 8 110 28 $blue
    $l = $ws.Range('B3').Left
    switch ($n) {
      'Umumiy' { Add-Slicer $wb $ws 'Tashkilot' $l 330 2 'Tashkilot'; Add-Slicer $wb $ws 'Holati' ($l + 336) 440 3 'Holati' }
      'Markaz' { Add-Slicer $wb $ws 'Holati' $l 440 3 'Holati'; Add-Slicer $wb $ws 'Filial' ($l + 446) 420 4 'Filial' }
      'Sinflar' { Add-Slicer $wb $ws 'Tashkilot' $l 330 2 'Tashkilot'; Add-Slicer $wb $ws 'Filial' ($l + 336) 330 3 'Filial' }
      'Chiqib ketganlar' { Add-Slicer $wb $ws 'Holati' $l 440 3 'Holati'; Add-Slicer $wb $ws 'Tashkilot' ($l + 446) 330 2 'Tashkilot' }
      'Bogcha' { Add-Slicer $wb $ws 'Holati' $l 440 3 'Holati'; Add-Slicer $wb $ws 'Guruh' ($l + 446) 480 3 'Guruh' }
      default { Add-Slicer $wb $ws 'Holati' $l 440 3 'Holati'; Add-Slicer $wb $ws 'Sinf' ($l + 446) 640 9 'Sinf' }
    }
    $ws.Activate(); [void]$ws.Range('A1').Select()
  }
  $half = ($total - 8) / 2; $k = 0
  foreach ($co in $d.ChartObjects()) {
    $co.Placement = 2; $co.Left = $l0 + $k * ($half + 8); $co.Width = $half; $co.Top = $d.Rows.Item(19).Top; $co.Height = $d.Rows.Item(34).Top - $co.Top - 4
    $c = $co.Chart; $co.RoundedCorners = $false; $c.ChartArea.Format.Line.ForeColor.RGB = (Rgb 217 222 230)
    $c.ChartTitle.IncludeInLayout = $true; $c.ChartTitle.Position = 0; $c.ChartTitle.Format.TextFrame2.TextRange.Font.Size = 12
    $c.PlotArea.InsideTop = 34; $c.PlotArea.InsideHeight = $co.Height - $(if ($k -eq 0) { 66 } else { 48 })
    $n1 = 0
    foreach ($se in $c.SeriesCollection()) {
      $dl = $se.DataLabels(); $dl.NumberFormatLinked = $false
      if ($k -eq 0) { $dl.NumberFormat = '0,0;;'; $dl.Position = -4108; $dl.Format.TextFrame2.TextRange.Font.Fill.ForeColor.RGB = (Rgb 255 255 255) } else { $dl.NumberFormat = '0'; $dl.Position = 2 }
      $n1++
    }
    $k++
  }
  $d.Activate(); [void]$d.Range('D4').Select()
  $x.CalculateFull()
  $err = 0
  foreach ($ws in $wb.Worksheets) { try { $err += $ws.UsedRange.SpecialCells(-4123, 16).Count } catch {} }
  "xato kataklar: $err"
  $wb.SaveAs($Out, 51)
  "saqlandi: $Out"
  $wb.Close($false)
} finally { $x.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($x) }
