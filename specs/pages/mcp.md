# MCP Reference (`docs/reference/mcp.md`)

**Type:** reference, listed as **MCP Reference** at the end of the site's
navigation, after **Command Reference**.

**Reader's goal:** connect an agent to SfM Explorer's MCP endpoint, and look
up a tool's arguments and what it does and returns, without starting the
viewer.

**Afterwards the reader** has an MCP client, or `sfm explorer-call`, talking
to a running SfM Explorer, has found the tool and arguments they need, and
knows which sfmtool release the tool list comes from.

**Before / after:** none; a reader arrives from the navigation or from
search.

## Content

`scripts/generate_mcp_reference.py` writes the page before every build and
serve, so nobody edits it and Git ignores it. It reads the tool catalog of the
sfmtool release that `pixi.toml` pins, through `sfmtool.explorer.tool_catalog`:
the catalog that `sfm explorer-call --list-tools` and `--schema` print, and
that the viewer serves as its tool list. The page holds:

- A first paragraph naming the sfmtool version, read from the installed
  package, and linking sfmtool's
  [`specs/gui/mcp-server.md`](https://github.com/sfmtool/sfmtool/blob/main/specs/gui/mcp-server.md)
  for how each tool behaves in full.
- **Connect**, three numbered steps: start the viewer with
  `sfm explorer --mcp`, with the line it prints, the default port and the
  title suffix that shows the endpoint is on; register the endpoint with an
  MCP client, with Claude Code's `claude mcp add` as the example and the
  reason to start the viewer first; and call a tool without a client through
  `sfm explorer-call`, linking its options on the Command Reference page.
- **Tools**: what each kind of tool (`read`, `write`, `input`, `save`,
  `quit`) does, then one heading per category that has tools, as the
  Command Reference groups commands. Under each category, one heading per
  tool in the catalog's order, with its kind, its description, and its
  arguments as a list: each argument's name, whether it is required, its
  type and bounds, and its description, with an object's own arguments in
  a list under it.
  A tool with arguments ends with its input schema as JSON, in a collapsed
  block titled **JSON schema**.
- **Examples**, when the catalog gives a tool example calls: under its
  arguments, each example's caption and its `sfm explorer-call` command, in
  a **Linux and macOS** tab and a **Windows PowerShell** tab. The JSON's
  lines are those `sfm explorer-call --schema` prints for the example,
  without its two-space indent, so a short array of numbers stays on one
  line. The commands have no prompts: in a `console` block, the copy button would drop the
  JSON's lines after the first. The PowerShell command pipes the JSON to
  standard input from a here-string, because Windows PowerShell 5.1 strips
  the double quotes from an argument. One sentence above the tools
  says that the examples' labels, image names and point indexes come from
  the Getting Started run.

The categories, their order and the examples come from the catalog. The
catalog of sfmtool 0.4.1 has neither, so the script holds a table of each
0.4.1 tool's category, as sfmtool's catalog gives it after 0.4.1. The table
is deleted when the pin moves to a release whose catalog has categories. A
tool missing from the table, or a name in it that the catalog lacks, stops
the build.

The descriptions are copied verbatim from the catalog, and they say what each
tool returns. The script writes them and the argument lists as HTML, so no
Markdown extension changes their text. The script stops the build on a kind,
or a JSON Schema keyword, it has no wording for, so nothing in the catalog is
left off the page. A new tool or argument in sfmtool appears when the pin
moves, without a change here. The site spec's rule on trimming does not
apply to the tool list: this page is the full listing.

The connection steps are written by hand in the script. They show the
default port, 8787, and `scene.sfmr` for the reader's own `.sfmr` file. They
are checked against a real run when the pin moves.

## Leaves out

- The reply's fields for each tool, beyond what its description says, the
  wire vocabulary and how each tool works: sfmtool's
  [`specs/gui/mcp-server.md`](https://github.com/sfmtool/sfmtool/blob/main/specs/gui/mcp-server.md).
- `sfm explorer-call`'s options: the Command Reference page.
- Setup for MCP clients other than Claude Code: the client's own
  documentation.
