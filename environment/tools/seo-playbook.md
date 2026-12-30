# Website SEO and AI discovery

**Goal:** Attract new customers through organic search and AI discovery. Grow relevant impressions, qualified visits, installs, and sales.

- **You MUST** identify the business goal and target audience first.
- **You MUST** review non-brand searches for SEO opportunities that can attract new customers.
- **You MUST** research both underserved queries already generating impressions and untapped search demand.
- **You MUST** explore opportunities across the product’s positioning, features, use cases, customer problems, competitors, alternatives and adjacent markets.
- **You MUST** expand each opportunity using search suggestions, related searches, competitor results and actual customer language.
- **You MUST** investigate relevant demand even when the website has no recorded impressions.
- **You MUST NOT** stop discovery after finding a few promising candidates or discard an entire topic based on one low-volume keyword.
- **You MUST** evaluate each opportunity based on search demand, competition, relevance, achievable traffic, and conversion potential.
- **You MUST** compare opportunities across all explored categories before recommending experiments.
- **You SHOULD** create new pages or improve existing ones based on which best serves the searcher.
- **You MUST** measure impressions, clicks, and business outcomes separately. Rankings and CTR are diagnostic metrics. Missing attribution does not mean zero conversions.

Use the sections relevant to the request. Keep product facts, query exports, target URLs and results in the project.
Check current first-party guidance before relying on a provider's controls, reports or eligibility rules.

## Find questions worth answering

1. Identify the language, country, platform and action the visitor wants to complete. Read the project's
   positioning, existing pages, search research and release dates. Separate website searches from app store searches.
2. In [Search Console Performance](https://support.google.com/webmasters/answer/17011259?hl=en), start with three
   months unless the task specifies another period. Record the property, search type, filters, actual dates, clicks,
   impressions, CTR and average position. For a snapshot, check pagination and preserve the report totals.
   Google hides some queries and aggregates pages differently. Sums of visible rows can differ from totals.
3. Filter by exact query and inspect Pages. Filter by exact URL and inspect Queries. Keep verified pairs separate
   from proposed matches. Split brand names, misspellings, searches for other products and unrelated traffic from
   relevant non-brand demand. Check country and device when they could explain a difference.
4. Find searches where the ranking URL only partly answers the question or a relevant page is missing.
   Compare these gaps with adjacent topics, including those with no recorded impressions. Apply the same criteria to brand and non-brand queries.
   Compare CTR at similar positions and under similar conditions. A handful of impressions cannot establish a trend.
   Check Insights for rising queries. Use Bing Webmaster Tools when available and keep its figures separate.
5. Try natural phrases in [Autocomplete](https://support.google.com/websearch/answer/7368877?hl=en), related searches
   and follow-up questions in search results. Check [Google Trends](https://support.google.com/trends/answer/4355000?hl=en)
   for top and rising searches. Suggestions depend on context. Trends measures relative interest. Use a dated,
   market-specific estimate such as Keyword Planner when monthly volume matters. Mark missing estimates as unknown.
6. Inspect the results for representative queries. Check whether people want an explanation, instructions, a
   comparison, a specific brand or an app. Group phrases that need the same answer. Assess organic competition
   from the results themselves. Keyword Planner competition measures advertiser activity. Propose a new page
   only for a distinct need the site can address with original evidence.

For each candidate, record the question, evidence, coverage gap, likely additional clicks and path to the desired action.
Explain why the site can compete and what evidence is missing. Check for traffic shifted from other URLs.
Label hypotheses. For example, a definition and a worked example can fit the same guide. A walkthrough for another
product needs verified steps and a separate reason to exist.

## Write and review

- Answer the question early in plain language. Use a descriptive title, main heading and summary. Introduce the
  product where it helps the reader act. Make its name, supported platforms, limitations and relevant costs clear.
- Add something readers can verify, such as a worked example, original measurements, screenshots or a tested
  procedure. Check claims against the current product and primary sources. Identify the publisher and disclose
  commercial ties. Describe hands-on experience only when it happened.
- Apply [Google's people-first checks](https://developers.google.com/search/docs/fundamentals/creating-helpful-content).
  Give the reader enough detail to finish the task. Google sets no preferred word count or keyword density.
  Keep project editorial constraints separate from ranking claims.
- Review [AI-assisted work](https://developers.google.com/search/docs/fundamentals/using-gen-ai-content) for accuracy,
  originality and usefulness, including metadata and captions. Explain how work was produced when readers would
  reasonably expect it. Never invent testing, sources, authors or results.
- Reject [spam tactics](https://developers.google.com/search/docs/essentials/spam-policies) such as keyword stuffing,
  doorway pages, mass-produced summaries, hidden instructions, link schemes and near-duplicate pages for query
  variants. Change publication or update dates only when the history supports them.

## Check the published URL

- Verify HTTP status, redirect destination, crawler access, index directives, canonical URL, rendered text, unique
  title and description, useful internal links and mobile usability. Check that structured data matches visible
  facts and is valid for the page type. Distinguish source inspection from testing the live page.
- Check [sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) coverage of
  canonical URLs. Use accurate dates of significant changes for `lastmod` or omit it. Inspect indexing exclusions
  and sample URLs with their crawl dates. Separate expected redirects and alternate URLs from current failures.
- Check Manual actions when investigating penalties. A clean report only rules out reported manual actions.
  Keep audits read-only unless the user authorizes changes.

## AI answers and crawler access

- Use the same evidence and readable public pages for people and AI search. State who the product helps, what it
  does and when it fits. Keep key facts in visible text with sources. [Google Search](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)
  requires no special AI schema or `llms.txt`. Access alone never guarantees a mention, citation or recommendation.
- Check each provider separately. Record effective robots groups, response headers, page directives and any
  relevant provider settings. Verify that specific user-agent groups retain intended restrictions. Protect private
  routes with authorization. Obtain explicit approval before changing crawler access or training permissions.
- **Google Search** — check Googlebot access, indexing, snippet eligibility and the
  [Search generative AI control](https://developers.google.com/search/docs/fundamentals/gen-ai-controls) for
  AI Overviews and AI Mode. Review generative AI reports separately from standard search metrics when available.
- **Gemini Apps** — [Google-Extended](https://developers.google.com/crawling/docs/google-extended) controls eligible
  uses for model training and retrieval of indexed content for answers outside Search. It is a robots product
  token and has no effect on Google Search ranking. Explain the combined permission before proposing a change.
- **ChatGPT** — [OAI-SearchBot and GPTBot](https://developers.openai.com/api/docs/bots) have independent controls
  for search and model training. Check the current provider documentation for other services.
- **Measurement** — use representative unbranded questions in the target language. Record the date, product,
  prompt, market, brand mention, recommendation, cited URL and factual errors separately. Treat a single answer
  as a sample. Use [Bing AI Performance](https://blogs.bing.com/webmaster/2026/2/Introducing-AI-Performance-in-Bing-Webmaster-Tools-Public-Preview/)
  for citation evidence where available. Keep citations, referrals and conversions separate.

## Measure changes

Compare equal, non-overlapping periods with matching filters and enough data after publication and recrawling.
Track the target query and URL alongside meaningful outcomes such as sign-ups or store visits. Flag reporting
lag, seasonality, redesigns and small samples before attributing a change to an edit.
