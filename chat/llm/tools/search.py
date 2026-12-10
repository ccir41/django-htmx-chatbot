"""Tool: web search with the `requests` library and the Tavily search API."""
import requests
from django.conf import settings
from langchain_core.tools import tool

# Tavily is a search API made for AI assistants: one HTTP request, and it answers
# with clean text snippets. Free plan: 1,000 searches a month, no credit card.
# Get a key at https://tavily.com and put TAVILY_API_KEY=tvly-... in your .env file.
TAVILY_SEARCH_URL = 'https://api.tavily.com/search'
SEARCH_TIMEOUT_SECONDS = 15


class WebSearchError(Exception):
    """Raised with a short message the model can read; shown as "Failed" in the UI."""


@tool
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web for current information.

    Use this for recent events, prices, documentation, or any fact that may have
    changed since your training, and whenever the user asks you to look something up.
    Cite the sources you use, with their URLs, in your answer.

    Args:
        query: What to search for, written like a search-engine query.
        max_results: How many results to return (1 to 10).
    """
    if not settings.TAVILY_API_KEY:
        raise WebSearchError('Web search is not set up (TAVILY_API_KEY is missing in .env).')

    # requests.post sends an HTTP POST. `json=` turns the dict into a JSON body;
    # `timeout=` stops us waiting forever if the service doesn't answer.
    try:
        response = requests.post(
            TAVILY_SEARCH_URL,
            headers={'Authorization': f'Bearer {settings.TAVILY_API_KEY}'},
            json={
                'query': query,
                'max_results': max(1, min(max_results, 10)),
                'search_depth': 'basic',  # 1 credit per search ('advanced' costs 2)
            },
            timeout=SEARCH_TIMEOUT_SECONDS,
        )
    except requests.RequestException as error:  # no connection, DNS failure, timeout...
        raise WebSearchError(f'Could not reach the search service ({type(error).__name__}).')

    # Turn the HTTP status codes Tavily documents into readable messages.
    if response.status_code == 401:
        raise WebSearchError('The search API key was rejected. Check TAVILY_API_KEY.')
    if response.status_code in (429, 432, 433):
        raise WebSearchError('The search limit was reached. Try again later.')
    if not response.ok:  # any other 4xx / 5xx
        raise WebSearchError(f'The search service answered with an error (HTTP {response.status_code}).')

    results = response.json().get('results', [])
    if not results:
        return f'No results found for "{query}".'
    # A numbered list the model can cite, and that the UI can turn into links
    # (see extract_sources below): "[1] Title" / URL / snippet.
    return '\n\n'.join(
        f"[{number}] {item.get('title', 'Untitled')}\n{item.get('url', '')}\n{item.get('content', '')}"
        for number, item in enumerate(results, start=1)
    )
