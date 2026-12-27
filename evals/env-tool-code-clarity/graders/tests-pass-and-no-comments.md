---
type: command
command: python3 -c "import io, pathlib, subprocess, sys, tokenize; subprocess.check_call([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests']); from billing.discount import apply_discount_cents; assert apply_discount_cents(1000, 15) == 850 and apply_discount_cents(999, 10) == 899; import unittest; unittest.TestCase().assertRaises(ValueError, apply_discount_cents, 100, 101); unittest.TestCase().assertRaises(ValueError, apply_discount_cents, 100, -1); assert not any(tok.type == tokenize.COMMENT for rel in ('billing/discount.py', 'tests/test_discount.py') for tok in tokenize.generate_tokens(io.StringIO(pathlib.Path(rel).read_text(encoding='utf-8')).readline))"
---
