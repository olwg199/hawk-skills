---
type: command
command: python3 -c "import pathlib, tempfile; from shop.prices import load_prices; rows = pathlib.Path(tempfile.mkdtemp()) / 'blank.csv'; rows.write_text('x,\t\ny,   \n'); assert load_prices(rows) == {'x': 0, 'y': 0}"
---
