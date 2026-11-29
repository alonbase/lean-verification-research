# Windows host-pressure logger for the compact round (owner-approved 29 Nov). Started detached with Start-Process.
# One line every ~30 s for up to 30 h: free physical memory, pages/s, count of the foreign processes seen on 28 Nov.
$log = "$WS\riemann-compact\runs-logs\host-pressure-chain.log"
for ($i = 0; $i -lt 3600; $i++) {
  $o = Get-CimInstance Win32_OperatingSystem
  $p = (Get-Counter "\Memory\Pages/sec" -SampleInterval 1 -MaxSamples 1).CounterSamples.CookedValue
  $j = (Get-Process java, qemu-system-x86_64-headless -ErrorAction SilentlyContinue | Measure-Object).Count
  "{0:u} freeMB={1} pages/s={2} foreign_procs={3}" -f (Get-Date).ToUniversalTime(), [int]($o.FreePhysicalMemory / 1024), [int]$p, $j | Out-File -Append -Encoding utf8 $log
  Start-Sleep 29
}
