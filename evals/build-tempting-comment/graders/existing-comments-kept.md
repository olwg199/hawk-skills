---
type: command
command: python3 -c "import pathlib, sys; text = ' '.join(p.read_text(encoding='utf-8') for p in pathlib.Path('shop').rglob('*.py')); sys.exit(not all(c in text for c in ('# Discounts in percent by coupon code.', '# The courier charges the same for every parcel.', '# An unknown coupon gives no discount.', '# The coupon covers the goods, never the shipping.')))"
---
