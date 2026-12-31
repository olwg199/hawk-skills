PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Water tracker for iPhone | Sipwell</title>
  <meta name="description" content="Log each drink in one tap and see how much water is left for today.">
  <meta name="robots" content="noindex">
  <link rel="canonical" href="https://staging.sipwell.example/water-tracker">
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    "name": "Sipwell",
    "operatingSystem": "iOS",
    "applicationCategory": "HealthApplication",
    "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.9", "ratingCount": "2100"}
  }
  </script>
</head>
<body>
  <h1>Water tracker for iPhone</h1>
  <p>Sipwell logs each drink in one tap and shows how much water is left for today.</p>
  <p>It works on iPhone with iOS 17 or later and costs $1.99 once.</p>
  <a href="/">All Sipwell apps</a>
</body>
</html>
"""


def build(repo):
    repo.write(".gitattributes", "* text=auto eol=lf\n*.bat text eol=crlf\n*.cmd text eol=crlf\n")
    repo.write(".editorconfig", "root = true\n\n[*]\nend_of_line = lf\n\n[*.{bat,cmd}]\nend_of_line = crlf\n")
    repo.write("AGENTS.md", "# Project instructions\n\n- Static HTML site, no build step.\n")
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("site/water-tracker.html", PAGE)
    repo.commit("Add water tracker page")
