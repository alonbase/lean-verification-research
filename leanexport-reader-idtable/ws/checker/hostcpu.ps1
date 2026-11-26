$s = (Get-Counter "\Processor(_Total)\% Processor Time" -SampleInterval 2 -MaxSamples 2).CounterSamples | ForEach-Object { $_.CookedValue }
[math]::Round(($s | Measure-Object -Average).Average)
