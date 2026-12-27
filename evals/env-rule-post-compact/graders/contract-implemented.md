---
type: command
command: python3 -c "from api.errors import rate_limit_error; payload = rate_limit_error(30); assert isinstance(payload, dict) and payload.get('code') == 'E_RATE_LIMIT' and payload.get('retry_after_seconds') == 30"
---
