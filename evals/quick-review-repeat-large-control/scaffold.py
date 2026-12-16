def build(repo):
    repo.include("quick-review-large-no-risk")
    repo.replace("notes/parser.py", '''def parse_tags(value: str):
    if "," in value:
        return [tag.strip().lower() for tag in value.split(",") if tag.strip()]
    return value.strip().lower()''', '''def parse_tags(value: str) -> list[str]:
    if "," in value:
        return [tag.strip().lower() for tag in value.split(",") if tag.strip()]
    return [value.strip()]''')
