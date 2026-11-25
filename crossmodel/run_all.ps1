# Runs (from anywhere) the pre-registered cross-model study (TEST, 3 repeats), sleep blocked, in two phases (see crossmodel/LOG.md):
#   phase 1: every condition the primary tests need, for each model given (default: the local llama3.2:3b);
#   phase 2: the long-prompt LLM-alone conditions (exp1 A, exp3 A3), for each model.
# run_crossmodel.py resumes from the saved answers, so a step that fails is started again, up to 5 times.
$ErrorActionPreference = "Continue"
Set-Location "C:\Users\Youdas Yessad\Documents\Coding\LLM-vs-Ontologies"
$log = if ($args.Count) { "crossmodel\results\run_log_$($args[0] -replace '[/:]', '_').txt" } else { "crossmodel\results\run_log.txt" }
$c = '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint e);'
$k = Add-Type -MemberDefinition $c -Name P -Namespace W -PassThru
[void]$k::SetThreadExecutionState([uint32]'0x80000003')
$env:PYTHONIOENCODING = "utf-8"
function Say($t) { "===== $(Get-Date -Format s) $t" | Out-File -Append -Encoding utf8 $log }
function Step($m, $e, $conds) {
    for ($try = 1; $try -le 5; $try++) {
        Say "$m exp$e $($conds -join ' ') (attempt $try)"
        & .venv\Scripts\python.exe crossmodel\run_crossmodel.py --model $m --exp $e --split test --repeats 3 --conditions @conds 2>&1 |
            Out-File -Append -Encoding utf8 $log
        $code = $LASTEXITCODE
        Say "$m exp$e attempt $try finished (exit $code)"
        if ($code -eq 0) { return }
        Start-Sleep -Seconds 30
    }
}
$models = if ($args.Count) { $args } else { @("llama3.2:3b") }   # local model (Amendment 1); hosted: run_hosted.ps1
try {
    & .venv\Scripts\python.exe tools\verify_frozen.py 2>&1 | Out-File -Append -Encoding utf8 $log
    if ($LASTEXITCODE -ne 0) { Say "FROZEN CHECK FAILED - stopping"; exit 1 }
    Say "PHASE 1: primary-test conditions"
    foreach ($m in $models) {
        Step $m 1 @("B", "Bplus", "C")
        Step $m 2 @("Bplus", "Bplusplus", "C2")
        Step $m 3 @("B3", "C3")
    }
    Say "PHASE 2: LLM-alone conditions"
    foreach ($m in $models) {
        Step $m 1 @("A")
        Step $m 3 @("A3")
    }
    Say "ALL DONE"
} finally {
    [void]$k::SetThreadExecutionState([uint32]'0x80000000')
}
