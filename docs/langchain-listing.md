# LangChain integration listing

Filed on 2026-12-20: [langchain-ai/docs#9064](https://github.com/langchain-ai/docs/issues/9064).

LangChain lists outside packages through an issue, not a pull request ([their rules](https://docs.langchain.com/oss/python/contributing/publish-langchain)). File it **after** the package is on PyPI, with the form [Integration listing](https://github.com/langchain-ai/docs/issues/new?template=06-integration-submission.yml). A maintainer reviews it and starts the automation that opens the docs pull request; do not open one yourself and do not tag maintainers.

The result is a row in the table of tools that links to our README. A page of its own in their docs needs 50,000 downloads a month.

| Field | Value |
|---|---|
| Title | `[integration]: langchain-filmstills` |
| Display or class name | `FilmstillsToolkit` |
| Language | `Python` |
| Component type | `tools` |
| PyPI package name | `langchain-filmstills` |
| npm package name | leave empty |
| Docs URL | `https://github.com/filmstills/langchain-filmstills` |
| Source repository | `filmstills/langchain-filmstills` |
| Capability flags | leave empty |
| Confirmations | check "The package is already published on PyPI and/or npm." |

Short provider description (limit 160 characters):

```text
Search shots from real films by description, image or line of dialogue, and get links to stills and short video clips.
```
