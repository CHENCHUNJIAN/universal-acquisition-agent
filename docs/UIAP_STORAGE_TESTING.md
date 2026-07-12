# UIAP Storage and Output Testing

UIAP writes artifacts to the project root storage directory by default.

Expected Windows local paths:

- `D:\learn\AI\universal-acquisition-agent\storage\raw`
- `D:\learn\AI\universal-acquisition-agent\storage\normalized`
- `D:\learn\AI\universal-acquisition-agent\storage\outputs`
- `D:\learn\AI\universal-acquisition-agent\storage\screenshots`
- `D:\learn\AI\universal-acquisition-agent\storage\runs`
- `D:\learn\AI\universal-acquisition-agent\storage\config`

Verification:

```powershell
Invoke-RestMethod http://localhost:8100/health
Invoke-RestMethod http://localhost:8100/api/storage/policy
.\scripts\windows\test.ps1
```

After a new task run, verify new files appear under `storage/outputs`, not `backend/storage/outputs`.

Outputs metadata checklist:

- Output format
- Title
- Run ID
- Task ID when available
- Intent when available
- Target when available
- Provider ID
- Output creation time
- Run execution time
- Retrieved time range
- File path
- Execution trace on run/acquisition result records

Migration note: old files under `backend/storage` can be manually moved to project root `storage` if needed.
