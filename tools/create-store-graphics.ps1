$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$destination = Join-Path $PSScriptRoot '../docs/store-assets'
[System.IO.Directory]::CreateDirectory($destination) | Out-Null

function Draw-GestureLogo($graphics, [float]$left, [float]$top, [float]$size) {
    $state = $graphics.Save()
    $graphics.TranslateTransform($left, $top)
    $graphics.ScaleTransform(($size / 48), ($size / 48))
    $path = [System.Drawing.Drawing2D.GraphicsPath]::new()
    $path.AddLine(14,25,14,13)
    $path.AddBezier(14,13,14,9,20,9,20,13)
    $path.AddLine(20,13,20,21)
    $path.AddLine(20,21,20,8)
    $path.AddBezier(20,8,20,4,26,4,26,8)
    $path.AddLine(26,8,26,21)
    $path.AddLine(26,21,26,11)
    $path.AddBezier(26,11,26,7,32,7,32,11)
    $path.AddLine(32,11,32,23)
    $path.AddLine(32,23,32,17)
    $path.AddBezier(32,17,32,13,38,13,38,18)
    $path.AddLine(38,18,38,30)
    $path.AddBezier(38,30,38,38,33,42,25,42)
    $path.AddBezier(25,42,18,42,15,38,12,34)
    $path.AddLine(12,34,7,28)
    $path.AddBezier(7,28,4,24,8,20,11,22)
    $path.AddLine(11,22,14,25)
    $path.CloseFigure()
    $graphics.FillPath([System.Drawing.Brushes]::White, $path)
    $detail = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(100,55,185), 1.5)
    $detail.StartCap = [System.Drawing.Drawing2D.LineCap]::Round
    $detail.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
    $graphics.DrawLine($detail,20,13,20,22)
    $graphics.DrawLine($detail,26,11,26,22)
    $graphics.DrawLine($detail,32,17,32,24)
    $detail.Dispose()
    $path.Dispose()
    $graphics.Restore($state)
}

function New-StoreGraphic([int]$width, [int]$height, [string]$name, [bool]$feature) {
    $image = [System.Drawing.Bitmap]::new($width, $height, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($image)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $rect = [System.Drawing.Rectangle]::new(0,0,$width,$height)
    $background = [System.Drawing.Drawing2D.LinearGradientBrush]::new($rect,
        [System.Drawing.Color]::FromArgb(12,17,37), [System.Drawing.Color]::FromArgb(77,35,145), 35)
    $g.FillRectangle($background,$rect)
    $background.Dispose()
    $pen = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(55,171,128,255),2)
    if ($feature) {
        foreach ($diameter in @(280,350,420,490)) {
            $g.DrawEllipse($pen,760-$diameter/2,250-$diameter/2,$diameter,$diameter)
        }
        Draw-GestureLogo $g 615 103 295
        $titleFont = [System.Drawing.Font]::new('Segoe UI',52,[System.Drawing.FontStyle]::Bold,[System.Drawing.GraphicsUnit]::Pixel)
        $bodyFont = [System.Drawing.Font]::new('Segoe UI',25,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
        $accentFont = [System.Drawing.Font]::new('Segoe UI',17,[System.Drawing.FontStyle]::Bold,[System.Drawing.GraphicsUnit]::Pixel)
        $accent = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(194,163,255))
        $g.DrawString('HAND GESTURE CONTROL',$accentFont,$accent,55,125)
        $g.DrawString('GestureMouse',$titleFont,[System.Drawing.Brushes]::White,50,160)
        $g.DrawString('Move, tap and scroll with your hand.',$bodyFont,$accent,55,237)
        $accent.Dispose(); $titleFont.Dispose(); $bodyFont.Dispose(); $accentFont.Dispose()
    } else {
        $g.DrawEllipse($pen,30,30,452,452)
        Draw-GestureLogo $g 65 57 385
    }
    $pen.Dispose(); $g.Dispose()
    $image.Save((Join-Path $destination $name),[System.Drawing.Imaging.ImageFormat]::Png)
    $image.Dispose()
}
New-StoreGraphic 512 512 'icon-512.png' $false
New-StoreGraphic 1024 500 'feature-1024x500.png' $true
