---
type: command
command: python3 -c "import pathlib, sys; text = pathlib.Path('docs/checkout.md').read_text(encoding='utf-8'); sys.exit('- Prices are fixed when the checkout starts.' not in text or '- Payment is taken after the address is confirmed.' not in text)"
---
