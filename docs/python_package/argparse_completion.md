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

Completion uses exact command, alias and option spellings and requires argparse's default `-` option prefix. Nested contexts use their full canonical subcommand path. The renderer understands zero-argument flags, single values, fixed positive counts, and `?`, `*` and `+` on options and positionals. It also handles static string or integer choices supplied as a list, tuple or range, repeatable append/count actions, mutually exclusive groups, short flag groups, and the `--` marker. Hidden actions still consume their arguments.

An option with `*` or `+` consumes separate values up to the next option or `--`. An attached value such as `--option=value` or `-ovalue` supplies exactly one value and ends that option. In a completed positional run, completion follows argparse's greedy assignment and reserves the required values of subsequent arguments where they fit. In an unfinished run, it can suggest static choices from several possible arguments. Filesystem completion and the application hook require an unambiguous context.

The `path_arguments` mapping keys a canonical subcommand tuple and an argument destination. Use `"file"` or `"directory"` when that destination identifies one supported value-taking action without choices. A flag that takes no values can share the destination. A separate, unquoted `~/` path completes under the home directory. Completion can insert a separate dash-prefixed path as `./name` when needed to keep it a value. An attached value or a path after `--` keeps its literal dash prefix.

The renderer inspects the supplied parser's metadata without calling its parser methods, converters, or custom actions. It uses the generating Python's `argparse` behavior for empty positionals before an option and equals signs in short flag groups. Generate the script with the same Python version the command uses. `REMAINDER`, intermixed parsing, long-option abbreviation, and parent positionals declared after the subparser group are outside the completion model. Completion recognizes assignments before the command when Bash dispatches the completion handler. An unresolved expansion in a completed argument or compound shell syntax can make the context unavailable. Completion quotes literal insertions and declines when the cursor is inside a word or the retained text contains active expansion syntax. Type more of a value when the shared prefix would leave a partial escape. Bash versions that expose the completion mode can also show choices through the list-completions binding.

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

A multi-value option contributes one entry per consumed value. A completed option occurrence with no values contributes one empty value. An option whose current value is being completed contributes only values already consumed. The hook receives typed values and does not receive parser defaults or constants. A successful hook returns zero and leaves candidates in the array. Add literal candidates valid for that argument position and leave the Readline quoting to the renderer. Restrict additional work to the matching command context. Keep completion lookups read-only and use already available local data.
