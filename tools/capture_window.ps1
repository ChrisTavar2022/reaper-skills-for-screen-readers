param([string]$out, [string]$title = "Video Window")
# Save a picture of a window (default: REAPER's video window) even when other windows cover it.
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System; using System.Text; using System.Runtime.InteropServices;
public class CapW {
  public delegate bool CB(IntPtr h, IntPtr p);
  [DllImport("user32.dll")] public static extern bool EnumWindows(CB cb, IntPtr p);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr parent, CB cb, IntPtr p);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
  public struct RECT { public int L, T, R, B; }
  public static IntPtr found = IntPtr.Zero;
  public static string want = "";
  static bool Check(IntPtr h, IntPtr p) {
    var s = new StringBuilder(256); GetWindowText(h, s, 256);
    if (s.ToString() == want) { found = h; return false; }
    return true;
  }
  public static IntPtr Find(string title) {
    want = title; found = IntPtr.Zero;
    EnumWindows(Check, IntPtr.Zero);
    if (found == IntPtr.Zero) EnumWindows((h, p) => { EnumChildWindows(h, Check, IntPtr.Zero); return found == IntPtr.Zero; }, IntPtr.Zero);
    return found;
  }
}
"@
$h = [CapW]::Find($title)
if ($h -eq [IntPtr]::Zero) { Write-Output "no window called $title"; exit 1 }
$r = New-Object CapW+RECT
[void][CapW]::GetWindowRect($h, [ref]$r)
$bmp = New-Object System.Drawing.Bitmap ($r.R - $r.L), ($r.B - $r.T)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$dc = $g.GetHdc()
[void][CapW]::PrintWindow($h, $dc, 2)
$g.ReleaseHdc($dc)
$bmp.Save($out)
Write-Output "saved $out ($($r.R - $r.L)x$($r.B - $r.T))"
