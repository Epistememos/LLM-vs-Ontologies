# Runs the four hosted models of Amendment 1 (OpenRouter) at the same time, one process per model, all conditions,
# TEST, 3 repeats. Each uses run_all.ps1's two phases and its own log (crossmodel/results/run_log_<model>.txt).
# Needs OPENROUTER_API_KEY in the environment.
$runAll = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) "run_all.ps1"
foreach ($m in "meta-llama/llama-3.1-8b-instruct", "mistralai/mistral-small-3.2-24b-instruct",
               "qwen/qwen-2.5-72b-instruct", "openai/gpt-4o-mini") {
    Start-Process powershell.exe -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$runAll`"", $m -WindowStyle Minimized
}
