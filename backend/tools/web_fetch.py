"""
WebFetch tool — fetch a URL and return its content as text.
"""
from backend.tools.base import format_error, truncate_result
from backend.constants import Tool


def _create_web_fetch_tool() -> Tool:
    name = "web_fetch"

    description = """Fetch the content of a URL and return it as plain text.

Use this when you need to:
- Read documentation from a URL
- Get content from a web page or API endpoint
- Fetch raw data from a public URL

Returns the text content of the page. HTML is not parsed — raw HTML is returned.
For API responses, the JSON body is returned as text.

Parameters:
  - url: The URL to fetch (http:// or https://)
"""

    parameters = {
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "The URL to fetch (must start with http:// or https://)."
            },
        },
        "required": ["url"]
    }

    def execute(url: str, **kwargs) -> str:
        try:
            import urllib.request
            import urllib.error

            if not url.startswith(("http://", "https://")):
                return "[Error] URL must start with http:// or https://"

            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; HiHarness/1.0)",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                }
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read()
                # Try to decode as utf-8, fall back to latin-1
                try:
                    content = raw.decode("utf-8")
                except UnicodeDecodeError:
                    content = raw.decode("latin-1")

                return truncate_result(content, max_chars=50000)
        except urllib.error.HTTPError as e:
            return f"[HTTPError {e.code}] {e.reason}"
        except urllib.error.URLError as e:
            return f"[URLError] {e.reason}"
        except Exception as e:
            return format_error(e)

    return Tool(
        name=name,
        description=description,
        parameters=parameters,
        input_schema_extra={},
        strict=True,
        max_result_size=50000,
        execute=execute,
    )


_web_fetch_tool = _create_web_fetch_tool()


def create_web_fetch_tool() -> Tool:
    return _web_fetch_tool
