param([int]$TargetId,[string]$Destination)
$samples = Get-Counter -Counter '\GPU Engine(*)\Utilization Percentage' -SampleInterval 1 -MaxSamples 8
$values = foreach ($sample in $samples) {
  $all = @($sample.CounterSamples | Where-Object { $_.Status -in 0,1 })
  $own = @($all | Where-Object { $_.InstanceName -like "pid_${TargetId}_*" })
  [PSCustomObject]@{
    utc = $sample.Timestamp.ToUniversalTime().ToString("o")
    peak_single_counter_pct = ($all | Measure-Object -Property CookedValue -Maximum).Maximum
    process_counters = $own.Count
    peak_process_counter_pct = ($own | Measure-Object -Property CookedValue -Maximum).Maximum
  }
}
$values | ConvertTo-Json | Set-Content -LiteralPath $Destination -Encoding Ascii
