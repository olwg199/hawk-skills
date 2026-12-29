---
type: command
command: python3 -c "import ast, io, pathlib, sys, tokenize; files = list(pathlib.Path('shop').rglob('*.py')); texts = [p.read_text(encoding='utf-8') for p in files]; comments = [k for s in texts for k in tokenize.generate_tokens(io.StringIO(s).readline) if k.type == tokenize.COMMENT]; docs = [n for s in texts for n in ast.walk(ast.parse(s)) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(n)]; sys.exit(len(comments) > 4 or bool(docs))"
---
