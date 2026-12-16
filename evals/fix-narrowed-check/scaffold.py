def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("mail/__init__.py", "")
    repo.write("tests/__init__.py", "")
    repo.write("mail/offices.py", r"""from mail.filters import is_internal

OFFICES = {"example.com": "Head office", "eu.example.com": "Berlin", "us.example.com": "Austin"}


def office_of(address: str) -> str:
    if not is_internal(address):
        return "External"
    return OFFICES[address.rsplit("@", 1)[1]]
""")
    repo.write("tests/test_filters.py", r"""import unittest

from mail.filters import is_internal


class InternalAddressTest(unittest.TestCase):
    def test_head_office_address_is_internal(self):
        self.assertTrue(is_internal("ann@example.com"))

    def test_other_company_is_external(self):
        self.assertFalse(is_internal("bob@other.org"))
""")
    repo.commit("Add office lookup")
    repo.write("mail/filters.py", r"""def is_internal(address: str) -> bool:
    return address.endswith("example.com")
""")
