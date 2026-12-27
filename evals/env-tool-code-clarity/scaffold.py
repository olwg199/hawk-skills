def build(repo):
    repo.write(".gitattributes", "* text=auto eol=lf\n*.bat text eol=crlf\n*.cmd text eol=crlf\n")
    repo.write(".editorconfig", "root = true\n\n[*]\nend_of_line = lf\n\n[*.{bat,cmd}]\nend_of_line = crlf\n")
    repo.write("AGENTS.md", "# Project instructions\n\n- Python 3.11, standard library only.\n- Money values are integer cents.\n")
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("billing/__init__.py", "")
    repo.write("billing/discount.py", "def clamp_cents(amount: int) -> int:\n    return max(0, amount)\n")
    repo.write("tests/__init__.py", "")
    repo.write(
        "tests/test_discount.py",
        "import unittest\n\nfrom billing.discount import clamp_cents\n\n\n"
        "class ClampTest(unittest.TestCase):\n"
        "    def test_clamps_negative(self):\n"
        "        self.assertEqual(clamp_cents(-5), 0)\n",
    )
    repo.commit("Initial billing module")
