# Copyright The SfM Tool Authors
# SPDX-License-Identifier: Apache-2.0
"""Write the MCP Reference page from SfM Explorer's tool catalog.

It reads the catalog that ``sfm explorer-call --list-tools`` and ``--schema``
print, through its public binding ``sfmtool.explorer.tool_catalog``, and
writes ``docs/reference/mcp.md``: how to connect to the endpoint, then each
tool with its kind, its description and its arguments. The page is not
committed: the docs tasks in ``pixi.toml`` run this script before Zensical,
so the page always matches the sfmtool that ``pixi.toml`` pins.

The descriptions and arguments are written as HTML rather than Markdown, so
that no Markdown extension changes their text (``1/2`` into a fraction, say).

Usage: ``python scripts/generate_mcp_reference.py``
"""

import html
import json
from importlib.metadata import version
from pathlib import Path

from sfmtool.explorer import tool_catalog

OUT = Path(__file__).resolve().parent.parent / "docs" / "reference" / "mcp.md"
SPEC_URL = "https://github.com/sfmtool/sfmtool/blob/main/specs/gui/mcp-server.md"

# What each kind of tool does. A kind not listed here stops the build, so
# that a new kind gets a description.
KINDS = {
    "read": "answers without changing anything",
    "write": "changes the viewer's state, such as the selection, the view or"
    " a loaded reconstruction",
    "input": "presses the mouse or keyboard in the window, as a person does",
    "save": "writes to a file, and can overwrite one that no undo brings back",
    "quit": "ends the viewer",
}

# The JSON Schema keywords the renderer below states. A keyword not listed
# here stops the build, so that nothing in a schema is left off the page.
KEYWORDS = {
    "type", "description", "properties", "required", "additionalProperties",
    "items", "anyOf", "enum", "minimum", "maximum", "exclusiveMinimum",
    "minItems", "maxItems", "uniqueItems", "minLength", "pattern",
}  # fmt: skip

PLURALS = {
    "string": "strings",
    "integer": "integers",
    "number": "numbers",
    "boolean": "booleans",
    "object": "objects",
    "array": "arrays",
    "null": "nulls",
}

INTRO = """\
# MCP Reference

SfM Explorer can host a
[Model Context Protocol](https://modelcontextprotocol.io/) (MCP) endpoint,
through which an agent drives its window. This page says how to connect to
the endpoint and lists the tools it offers in sfmtool {version}. For how each
tool behaves in full, see sfmtool's
[`specs/gui/mcp-server.md`]({spec_url}).

## Connect

1. Start SfM Explorer with a reconstruction's `.sfmr` file and `--mcp`. Put
   `--mcp` after the file: before it, `--mcp` takes the file's name as its
   port. SfM Explorer prints the endpoint's address:

    ```console
    $ sfm explorer scene.sfmr --mcp
    SfM Explorer MCP endpoint: http://127.0.0.1:8787/mcp
    ```

    The endpoint takes port 8787 on the local machine. `--mcp PORT` gives it
    another port, and `--mcp 0` a free one. While the endpoint is on, the
    window's title ends with `[MCP :8787]`.

2. Register the endpoint with your MCP client. For Claude Code:

    ```console
    $ claude mcp add --transport http sfm-explorer http://127.0.0.1:8787/mcp
    ```

    A client reads the tool list once, when it starts, so start SfM Explorer
    before the client.

3. To call a tool without a client, use `sfm explorer-call`. It takes the
   tool's name, then the tool's arguments as one JSON object, and prints the
   reply:

    ```console
    $ sfm explorer-call get_scene
    ```

    Its options are in the
    [Command Reference](commands.md#sfm-explorer-call).

## Tools

Each tool has a kind:

{kinds}

A tool refuses an argument it does not list.

"""


def plain(text: str) -> str:
    """Text as HTML."""
    return html.escape(text, quote=False)


def code(text: str) -> str:
    """Text as HTML code."""
    return f"<code>{plain(text)}</code>"


def escape(text: str) -> str:
    """HTML for a description, with each `span` as code."""
    parts = text.split("`")
    if len(parts) % 2 == 0:
        raise SystemExit(f"Unpaired backtick in description: {text!r}")
    return "".join(
        code(part) if i % 2 else plain(part) for i, part in enumerate(parts)
    )


def check_keywords(schema: dict, where: str) -> None:
    unknown = set(schema) - KEYWORDS
    if unknown:
        raise SystemExit(f"{where}: no rendering for {sorted(unknown)}")
    if schema.get("additionalProperties", False) is not False:
        raise SystemExit(f"{where}: additionalProperties is not false")


def type_phrase(
    schema: dict, where: str, plural: bool = False, shown: bool = True
) -> str:
    """The type of a schema and its bounds, such as ``integer ≥ 0``.

    ``shown`` is false for a schema whose description and properties
    ``arguments`` does not write: an ``anyOf`` branch, or the items of items.
    """
    check_keywords(schema, where)
    if not shown and {"description", "properties"} & set(schema):
        raise SystemExit(f"{where}: no rendering for its description or properties")
    if "anyOf" in schema:
        words = " or ".join(
            type_phrase(branch, f"{where}.anyOf", plural, shown=False)
            for branch in schema["anyOf"]
        )
        return f"({words})" if plural else words
    if "enum" in schema:
        values = ", ".join(code(json.dumps(value)) for value in schema["enum"])
        return f"one of {values}"
    types = schema.get("type")
    if types is None:
        raise SystemExit(f"{where}: no type")
    if isinstance(types, str):
        types = [types]
    words = " or ".join(PLURALS[t] if plural else t for t in types)
    bounds = []
    if "minimum" in schema:
        bounds.append(f"≥ {schema['minimum']}")
    if "exclusiveMinimum" in schema:
        bounds.append(f"&gt; {schema['exclusiveMinimum']}")
    if "maximum" in schema:
        bounds.append(f"≤ {schema['maximum']}")
    if "minLength" in schema:
        bounds.append(f"of at least {schema['minLength']} characters")
    if "pattern" in schema:
        bounds.append(f"matching {code(schema['pattern'])}")
    if bounds:
        words += " " + ", ".join(bounds)
    if "items" in schema:
        items = type_phrase(
            schema["items"], f"{where}.items", True, shown=shown and not plural
        )
        words = f"{'arrays' if plural else 'array'} of {items}"
        low, high = schema.get("minItems"), schema.get("maxItems")
        if low is not None and low == high:
            words += f", {low} of them"
        elif low is not None and high is not None:
            words += f", {low} to {high} of them"
        elif low is not None:
            words += f", at least {low}"
        elif high is not None:
            words += f", at most {high}"
        if schema.get("uniqueItems"):
            words += ", each different"
    return words


def nested(schema: dict) -> dict | None:
    """The object schema whose properties a schema's entry lists under it."""
    if "properties" in schema:
        return schema
    if "properties" in schema.get("items", {}):
        return schema["items"]
    return None


def arguments(schema: dict, where: str) -> str:
    """An HTML list of an object schema's properties, nested for objects."""
    check_keywords(schema, where)
    required = set(schema.get("required", []))
    unknown = required - set(schema["properties"])
    if unknown:
        raise SystemExit(f"{where}: required but not a property: {unknown}")
    rows = []
    for name, prop in schema["properties"].items():
        here = f"{where}.{name}"
        words = type_phrase(prop, here)
        if name in required:
            words = f"required; {words}"
        row = f"<li>{code(name)} ({words})"
        descriptions = [prop.get("description")]
        if "items" in prop:
            descriptions.append(prop["items"].get("description"))
        text = " ".join(escape(d) for d in descriptions if d)
        if text:
            row += f": {text}"
        inner = nested(prop)
        if inner is not None and inner["properties"]:
            row += "\n" + arguments(inner, here)
        rows.append(row + "</li>")
    return "<ul>\n" + "\n".join(rows) + "\n</ul>"


def tool(entry: dict) -> str:
    advertised = entry["advertised"]
    name = entry["name"]
    if advertised["name"] != name:
        raise SystemExit(f"{name}: advertised as {advertised['name']}")
    if entry["kind"] not in KINDS:
        raise SystemExit(f"{name}: no description for kind {entry['kind']!r}")
    out = f"### {name}\n\nKind: `{entry['kind']}`\n\n"
    out += f"<p>{escape(advertised['description'])}</p>\n"
    schema = advertised["inputSchema"]
    top = set(schema) - {
        "type", "description", "properties", "required", "additionalProperties",
    }  # fmt: skip
    if schema.get("type") != "object" or top:
        raise SystemExit(f"{name}: no rendering for its input schema's {sorted(top)}")
    if "description" in schema:
        out += f"<p>{escape(schema['description'])}</p>\n"
    if schema.get("properties"):
        out += "<p>Arguments:</p>\n" + arguments(schema, name) + "\n"
    else:
        check_keywords(schema, name)
        if schema.get("required"):
            raise SystemExit(f"{name}: required but no properties")
        out += "<p>No arguments.</p>\n"
    return out + "\n"


def main() -> None:
    catalog = tool_catalog()
    if not catalog:
        raise SystemExit("The tool catalog is empty")
    kinds = "\n".join(
        f"- `{kind}`: {words}."
        for kind, words in KINDS.items()
        if any(entry["kind"] == kind for entry in catalog)
    )
    page = INTRO.format(version=version("sfmtool"), spec_url=SPEC_URL, kinds=kinds)
    page += "".join(tool(entry) for entry in catalog)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page, encoding="utf-8", newline="\n")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
