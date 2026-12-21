# Bash completion for argparse

Use `la_dev_codex_plugins.argparse_completion` to generate a sourceable Bash script from an existing Python argument parser. The renderer runs on Python 3.6+ with the standard library. The generated script works with Bash 3.2+ and uses Bash builtins for ordinary completion.

```python
import argparse
from pathlib import Path

from la_dev_codex_plugins import argparse_completion

parser = argparse.ArgumentParser(prog="archive-tool")
commands = parser.add_subparsers()
export = commands.add_parser("export", aliases=["save"])
export.add_argument("--format", choices=["json", "text"])
export.add_argument("--output")

script = argparse_completion.render_bash(
    parser,
    command="archive-tool",
    path_arguments={(("export",), "output"): "file"},
)
Path("archive-tool.bash").write_text(script, encoding="utf-8")
```

Source the generated script from a trusted path in Bash before using Tab, or install it through an existing user completion loader. Regenerate it when the parser changes. The API returns script text and leaves file placement to the caller. Sourcing scripts for several command basenames keeps each registration independent.

## Parser coverage

Completion uses exact command, alias and option spellings and requires argparse's default `-` option prefix. Nested contexts use their full canonical subcommand path. The renderer understands zero-argument flags, single values, fixed positive argument counts, optional values and positionals, static string or integer choices supplied as a list, tuple, or range, repeatable append/count actions, mutually exclusive groups, `--option=value`, attached short values, short flag groups, and `--` before positional values. Hidden actions still consume their arguments. The `path_arguments` mapping keys a canonical subcommand tuple and an argument destination. The values `"file"` and `"directory"` enable literal filesystem completion.

The parser is inspected when the script is rendered. Completion never calls `parse_args`, Python type converters, or the target command. Use the supported forms for useful completion where a command mixes arguments and subcommands. Variable-length argument forms, long-option abbreviation, shell expansions and redirections can make the context unavailable. A path hint requires a supported value-taking argument. Optional positionals immediately before subcommands can suggest either value or subcommand. An exact subcommand name selects the child context in ambiguous input. Completion stops when it cannot follow the supplied tokens safely. A typed assignment before the command and simple command separators are recognized. Values are matched literally and quoted for insertion. A separate path word beginning with an unquoted, unescaped `~/` completes under the home directory. Completion declines when it would leave active expansion syntax in the retained prefix or when the cursor is inside a word. When quoting makes an ambiguous match unsafe to insert, type more of the value. Bash versions that expose the completion mode can also show the choices through the list-completions binding.

## Optional application hook

Pass `hook="my_completion_policy"` and define that trusted Bash function before completing the command. The hook runs with these local variables:

| Variable                 | Meaning                                                                |
|--------------------------|------------------------------------------------------------------------|
| `completion_command`     | Registered command basename                                            |
| `completion_path`        | Array of canonical subcommand names                                    |
| `completion_destination` | Destination of the option value or positional argument being completed |
| `completion_value`       | Decoded prefix of the current value or word                            |
| `completion_end_options` | `1` after the end-of-options marker, otherwise `0`                     |
| `completion_seen_names`  | Array of destinations for consumed options                             |
| `completion_seen_values` | Corresponding literal values, with empty values for valueless flags    |
| `completion_candidates`  | Array of literal candidates that the hook may filter or extend         |

A multi-value option contributes one entry per consumed value. An optional-value option followed by another option without an intervening value contributes an empty value. The hook receives typed values and does not receive parser defaults or constants. A successful hook returns zero and leaves candidates in the array. Add raw values and leave the Readline quoting to the renderer. Restrict additional work to the matching command context. Keep completion lookups read-only and use already available local data.
