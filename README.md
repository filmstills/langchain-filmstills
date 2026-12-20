# filmstills for LangChain

LangChain tools for [filmstills](https://filmstills.io/integrations/langchain?utm_source=langchain): an agent searches reference shots from real films by description, by image or by a line of dialogue, and gets stills and short clips.

```bash
pip install langchain-filmstills
```

Python 3.11 or newer, LangChain 1.x (`langchain-core` 1.4.7 or newer). Create an API key at [filmstills.io/account/api](https://filmstills.io/account/api?utm_source=langchain); the free plan includes the API.

## Quick start

```python
from langchain.agents import create_agent
from langchain_filmstills import FilmstillsToolkit

toolkit = FilmstillsToolkit()  # reads FILMSTILLS_API_KEY, or pass api_key="fs_…"

agent = create_agent("anthropic:claude-sonnet-5-5", toolkit.get_tools())
answer = agent.invoke(
    {"messages": [{"role": "user", "content": "Find three lonely diner shots at night, with links"}]}
)
print(answer["messages"][-1].content)
```

Any chat model with tool calling works; this one needs `pip install "langchain[anthropic]"`.

## Tools

| Class | Name for the model | What it does |
|---|---|---|
| `FilmstillsSearch` | `filmstills_search` | Shots by a description of what one frame shows |
| `FilmstillsImageSearch` | `filmstills_search_by_image` | Shots that look like an image at a public link |
| `FilmstillsDialogueSearch` | `filmstills_search_dialogue` | Where a line is spoken, and the shot on screen |
| `FilmstillsSimilar` | `filmstills_similar` | More shots like one from a result |
| `FilmstillsGetImage` | `filmstills_get_image` | A link to the image, up to 1920 px wide |
| `FilmstillsGetClip` | `filmstills_get_clip` | Orders a video clip, waits for it and gives a link |

The searches take filters: shot size, light, color, number of faces, aspect ratio, live action, animation or series, decade and film; the search by dialogue takes only the film.

To give an agent fewer tools, pass only the ones it needs: `create_agent(model, [FilmstillsSearch()])`.

## One tool by itself

```python
from langchain_filmstills import FilmstillsSearch

search = FilmstillsSearch()
print(search.invoke({"query": "neon rain at night", "light": "low_key", "limit": 2}))
```

```text
1. Blade Runner 2049 (2017), dir. Denis Villeneuve, DP Roger Deakins [blade-runner-2049-2017] 02:26:02 | medium, low_key, 2.39:1, orange/brown, 3 faces
   id: 1RNJ47E65GH2BH8VGS9ZM5H3BV | https://filmstills.io/frame/1RNJ47E65GH2BH8VGS9ZM5H3BV
…
```

The model gets this short text. Your code gets the whole answer of the [API](https://filmstills.io/docs/api?utm_source=langchain) in the `artifact` of the tool message:

```python
message = search.invoke(
    {"name": search.name, "args": {"query": "neon rain at night"}, "id": "1", "type": "tool_call"}
)
for shot in message.artifact["data"]:
    print(shot["film"]["title"], shot["timecode"], shot["url"])
```

Every tool is async too: `await search.ainvoke({"query": "neon rain at night"})`.

## Errors

A tool does not stop the agent. A used-up plan, a rate limit, an unknown shot or a wrong argument comes to the model as text, in a tool message with `status="error"`; nothing found is a normal answer with advice. To get an exception instead, pass `handle_tool_error=False` to a tool: it raises `ToolException`.

A clip can take a minute. `FilmstillsGetClip` waits for up to `wait_seconds` (120 by default), then tells the model to call again for the same clip.

## Limits

Calls, searches, downloads and clips count against [your plan](https://filmstills.io/pricing?utm_source=langchain). The API takes up to 60 requests a minute and up to 3 searches at a time; when it is busy, the tools wait and try again.

## Other ways in

- [filmstills for Python](https://github.com/filmstills/filmstills-python), the client under these tools
- [filmstills for JavaScript and TypeScript](https://github.com/filmstills/filmstills-js)
- [filmstills for PHP and Laravel](https://github.com/filmstills/filmstills-php)
- [MCP server](https://filmstills.io/api?utm_source=langchain) for Claude, ChatGPT, Cursor and other assistants

## License

MIT, for this package. Film stills belong to their rights holders; see the [terms](https://filmstills.io/terms?utm_source=langchain).
