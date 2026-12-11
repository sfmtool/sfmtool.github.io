# Copyright The SfM Tool Authors
# SPDX-License-Identifier: Apache-2.0
"""Write the MCP Reference page from SfM Explorer's tool catalog.

It reads the catalog that ``sfm explorer-call --list-tools`` and ``--schema``
print, through its public binding ``sfmtool.explorer.tool_catalog``, and
writes ``docs/reference/mcp.md``: how to connect to the endpoint, then each
tool under its category, with its kind, its description, its arguments, any
example calls and its JSON schema. The page is not
committed: the docs tasks in ``pixi.toml`` run this script before Zensical,
so the page always matches the sfmtool that ``pixi.toml`` pins.

The descriptions and arguments are written as HTML rather than Markdown, so
that no Markdown extension changes their text (``1/2`` into a fraction, say).

Usage: ``python scripts/generate_mcp_reference.py [OUT]``, where ``OUT``
writes the page somewhere other than ``docs/reference/mcp.md``.
"""

import html
import json
import sys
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

# The category of each tool in sfmtool 0.4.1, whose catalog has none. The
# titles, their order and each tool's category are those of the catalog that
# gives each tool a ``category`` (sfmtool 0.5 onward). When the catalog has
# categories, this script uses them and does not read this table: delete the
# table when ``pixi.toml`` pins such a release. Measurements has no tool in
# 0.4.1, so the page leaves its heading out. A tool the table lacks, or a name
# in it that the catalog lacks, stops the build.
CATEGORIES = {
    "Scene and selection": [
        "get_scene", "select_reconstruction", "select_camera_image",
        "select_camera_intrinsics", "select_point", "clear_selection",
        "set_reconstruction_display", "set_reconstruction_transform",
        "set_reconstruction_transform_from_patch", "bake_reconstruction_transform",
        "solo_reconstruction",
    ],
    "Files and versions": [
        "get_reconstruction_history", "open_reconstruction", "close_reconstruction",
        "undo", "redo", "jump_to_version", "save_reconstruction", "open_index_files",
        "build_sift_files", "build_index_files", "close_index_files",
    ],
    "Camera images, intrinsics and points": [
        "list_camera_images", "get_camera_image", "get_camera_intrinsics",
        "get_intrinsic_adjustments", "get_point", "find_points",
    ],
    "Measurements": [],
    "Editing a reconstruction": [
        "delete_point", "delete_points", "retriangulate_point",
        "retriangulate_all_points", "refit_all_points", "refine_all_normals",
        "prune_covered_observations", "delete_camera_image", "move_camera_image",
        "resect_camera_image", "add_camera_image_to_tracks", "bundle_adjust",
        "switch_camera_model", "propose_camera_model", "cancel_camera_model_proposal",
        "convert_to_embedded_patches",
    ],
    "The bench": [
        "get_bench", "get_bench_track", "create_bench_cluster", "create_bench_track",
        "create_bench_tracks", "create_track_at_pixel", "find_nearby_tracks",
        "focus_bench_item", "unfocus_bench_item", "rename_bench_item",
        "discard_bench_item", "duplicate_bench_item", "split_bench_track",
        "commit_bench_track", "set_bench_track_stage",
    ],
    "Bench track observations and patches": [
        "add_bench_track_observation", "translate_bench_patch",
        "sight_bench_observation", "shape_bench_observation", "resize_bench_patch",
        "resize_bench_shape", "tilt_bench_patch", "spin_bench_patch",
        "spin_bench_shape", "set_bench_observation_verdict", "pin_bench_observations",
        "unpin_bench_observations", "set_bench_track_reference",
        "apply_bench_track_thresholds", "select_bench_observations", "fit_bench_track",
        "fit_bench_track_normal", "search_bench_track_descriptors",
        "search_bench_track_geometry",
    ],
    "Display and view": [
        "get_image_detail_display", "get_image_detail_view", "get_viewer_3d_display",
        "get_track_table_query", "set_image_detail_display", "set_image_detail_view",
        "set_viewer_3d_display", "set_track_table_query", "set_view",
    ],
    "Window and panels": [
        "get_window_layout", "set_window_layout", "show_panel", "hide_panel", "quit",
    ],
    "Background tasks and the Action Log": [
        "get_action_log", "get_timing_detail", "set_timing_detail",
        "get_background_tasks", "cancel_background_tasks",
    ],
    "Screenshots and input": [
        "screenshot", "get_widgets", "click", "hover", "drag", "scroll", "press_key",
        "type_text",
    ],
}  # fmt: skip

# Said once above the tools when the catalog has example calls.
EXAMPLES_NOTE = (
    "The examples' labels, image names and point indexes come from the"
    " [Getting Started](../tutorials/getting-started.md) run, and yours will"
    " differ.\n\n"
)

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

{examples_note}"""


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
    out = f"#### {name}\n\nKind: `{entry['kind']}`\n\n"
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
    out += "\n"
    if entry.get("examples"):
        out += "<p>Examples:</p>\n\n"
        out += "".join(example(name, ex) for ex in entry["examples"])
    if schema.get("properties"):
        out += '??? note "JSON schema"\n\n' + indent(fence("json", pretty(schema)))
    return out


def pretty(value) -> str:
    """JSON with 2-space indents, keys in the catalog's order."""
    return json.dumps(value, indent=2, ensure_ascii=False)


# The widest line an example's arguments put an array on in one piece. The
# page writes the JSON from column 0, and ``sfm explorer-call --schema``
# allows 80 columns for it indented two spaces, so the page breaks the same
# arrays as ``--schema``.
EXAMPLE_WIDTH = 80 - 2


def example_json(value, indent: str = "", start: int = 0, end: int = 0) -> str:
    """``value`` as JSON for an example, as ``--schema`` writes it: on a line
    indented by ``indent``, after ``start`` columns of that line and before
    ``end`` columns more (a comma). An object puts each key on a line of its
    own, indented two spaces more. An array of scalars, or of arrays of
    scalars, is written on one line, as ``[0.0, -4.0, 2.0]``, when that line
    is at most ``EXAMPLE_WIDTH`` columns; any other array puts each element on
    a line of its own, written by the same rule."""
    if isinstance(value, dict) and value:
        inner = indent + "  "
        lines = []
        for number, (key, item) in enumerate(value.items(), 1):
            head = f"{inner}{json.dumps(key, ensure_ascii=False)}: "
            comma = "," if number < len(value) else ""
            body = example_json(item, inner, len(head), len(comma))
            lines.append(head + body + comma)
        return "{\n" + "\n".join(lines) + f"\n{indent}}}"
    if isinstance(value, list) and value:
        one_line = json.dumps(value, ensure_ascii=False)
        if (
            all(
                is_scalar(item)
                or (isinstance(item, list) and all(map(is_scalar, item)))
                for item in value
            )
            and start + len(one_line) + end <= EXAMPLE_WIDTH
        ):
            return one_line
        inner = indent + "  "
        lines = []
        for number, item in enumerate(value, 1):
            comma = "," if number < len(value) else ""
            body = example_json(item, inner, len(inner), len(comma))
            lines.append(inner + body + comma)
        return "[\n" + "\n".join(lines) + f"\n{indent}]"
    return json.dumps(value, ensure_ascii=False)


def is_scalar(value) -> bool:
    """Whether ``value`` is a JSON string, number, boolean or null."""
    return not isinstance(value, (dict, list))


def fence(language: str, text: str) -> str:
    return f"```{language}\n{text}\n```\n\n"


def indent(text: str) -> str:
    """Text indented 4 spaces, to sit in a collapsible block or a tab."""
    return "".join(
        f"    {line}" if line.strip() else line for line in text.splitlines(True)
    )


def example(name: str, ex: dict) -> str:
    """An example call: its caption, then the command for bash and for
    PowerShell, or one command when it has no arguments."""
    out = f"<p>{escape(ex['caption'])}</p>\n\n"
    if not ex["arguments"]:
        return out + fence("bash", f"sfm explorer-call {name}")
    args = example_json(ex["arguments"])
    if "'" in args:
        raise SystemExit(
            f"{name}: an example's arguments contain ', which would end"
            " bash's single-quoted string"
        )
    bash = f"sfm explorer-call {name} '{args}'"
    # Windows PowerShell 5.1 strips the double quotes from an argument passed
    # to a program, so the JSON goes to standard input in a here-string.
    powershell = f"@'\n{args}\n'@ | sfm explorer-call {name} -"
    return (
        out
        + '=== "Linux and macOS"\n\n'
        + indent(fence("bash", bash))
        + '=== "Windows PowerShell"\n\n'
        + indent(fence("powershell", powershell))
    )


def categories(catalog: list[dict]) -> dict[str, list[dict]]:
    """Each category's title, in order, mapped to its tools in the catalog's
    order: the catalog's own categories when it has them, else the table's."""
    grouped: dict[str, list[dict]] = {}
    if all("category" in entry for entry in catalog):
        for entry in catalog:
            title = entry["category"]
            if title in grouped and list(grouped)[-1] != title:
                raise SystemExit(f"{entry['name']}: category {title!r} is split")
            grouped.setdefault(title, []).append(entry)
        return grouped
    if any("category" in entry for entry in catalog):
        raise SystemExit("Some tools in the catalog have a category and some not")
    names = {entry["name"] for entry in catalog}
    listed = [name for tools in CATEGORIES.values() for name in tools]
    extra = set(listed) - names
    if extra:
        raise SystemExit(f"CATEGORIES lists tools not in the catalog: {sorted(extra)}")
    unlisted = names - set(listed)
    if unlisted:
        raise SystemExit(f"CATEGORIES lacks the tools {sorted(unlisted)}")
    twice = {name for name in listed if listed.count(name) > 1}
    if twice:
        raise SystemExit(f"CATEGORIES lists the tools {sorted(twice)} twice")
    for title, tools in CATEGORIES.items():
        members = [entry for entry in catalog if entry["name"] in tools]
        if members:
            grouped[title] = members
    return grouped


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    catalog = tool_catalog()
    if not catalog:
        raise SystemExit("The tool catalog is empty")
    kinds = "\n".join(
        f"- `{kind}`: {words}."
        for kind, words in KINDS.items()
        if any(entry["kind"] == kind for entry in catalog)
    )
    has_examples = any(entry.get("examples") for entry in catalog)
    page = INTRO.format(
        version=version("sfmtool"),
        spec_url=SPEC_URL,
        kinds=kinds,
        examples_note=EXAMPLES_NOTE if has_examples else "",
    )
    for title, entries in categories(catalog).items():
        page += f"### {title}\n\n" + "".join(tool(entry) for entry in entries)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8", newline="\n")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
