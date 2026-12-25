"""Extract argparse metadata and render a self-contained Bash script."""

import argparse
import collections
import hashlib
import re
import shlex

from . import _bash

_REPEATABLE = (argparse._AppendAction, argparse._AppendConstAction, argparse._CountAction)
_Action = collections.namedtuple("_Action", "dest minimum maximum repeat visible groups hint choices")
_Context = collections.namedtuple("_Context", "flags flag_ids positionals child_names children child_labels before_children actions")


def _array(name, values):
    return name + "=(" + " ".join(shlex.quote(str(value)) for value in values) + ")"


def _counts(action):
    if action.nargs is None:
        return 1, 1
    if isinstance(action.nargs, int):
        return action.nargs, action.nargs
    return {"?": (0, 1), "*": (0, -1), "+": (1, -1)}.get(action.nargs, (-1, 0))


def _hints(parser, path, path_arguments):
    hints = {}
    for (owner, dest), hint in path_arguments.items():
        if owner != path:
            continue
        matches = []
        for action in parser._actions:
            minimum, maximum = _counts(action)
            if action.dest == dest and action.choices is None and minimum >= 0 and maximum != 0:
                matches.append(action)
        if len(matches) != 1:
            raise ValueError("Path hint must select one supported value-taking action without choices: {!r}".format((path, dest)))
        hints[matches[0]] = hint
    return hints


def _choices(action):
    if isinstance(action.choices, (list, tuple, range)) and all(isinstance(choice, (str, int)) for choice in action.choices):
        return tuple(collections.OrderedDict.fromkeys(str(choice) for choice in action.choices))
    return ()


def _argparse_rules():
    """Detect grammar differences using an independent parser with inert actions."""
    probe = argparse.ArgumentParser(add_help=False)
    head = probe.add_argument("head")
    tail = probe.add_argument("tail", nargs="?")
    trim_empty = probe._match_arguments_partial([head, tail], "AO") == [1]
    probe.add_argument("-v", action="store_true")
    probe.add_argument("-i")
    matches, _ = probe.parse_known_args(["-vi=probe", "head"])
    return int(trim_empty), int(matches.i == "probe")


def _inspect(parser, path_arguments):
    contexts = []
    remaining = set(path_arguments)

    def visit(current, path):
        if current.prefix_chars != "-":
            raise ValueError("Completion requires the default argparse option prefix '-'")
        index = len(contexts)
        contexts.append(None)
        hints = _hints(current, path, path_arguments)
        option_names = []
        option_ids = []
        positional_ids = []
        child_names = []
        child_ids = []
        child_labels = []
        actions = []
        before_children = 0
        subparsers = False
        for action in current._actions:
            if isinstance(action, argparse._SubParsersAction):
                subparsers = True
                before_children = len(positional_ids)
                aliases = {}
                for name, child in action.choices.items():
                    if child not in aliases:
                        aliases[child] = (visit(child, (*path, name)), name)
                    child_index, canonical = aliases[child]
                    child_names.append(name)
                    child_ids.append(child_index)
                    child_labels.append(canonical)
                continue
            action_id = len(actions)
            key = path, action.dest
            hint = hints.get(action, "")
            minimum, maximum = _counts(action)
            if hint:
                remaining.remove(key)
            groups = tuple(str(i) for i, group in enumerate(current._mutually_exclusive_groups) if action in group._group_actions)
            actions.append(_Action(action.dest, minimum, maximum, int(isinstance(action, _REPEATABLE)), int(action.help != argparse.SUPPRESS), " ".join(groups), hint, _choices(action)))
            if action.option_strings:
                option_names.extend(action.option_strings)
                option_ids.extend([action_id] * len(action.option_strings))
            else:
                positional_ids.append(action_id)
        contexts[index] = _Context(option_names, option_ids, positional_ids, child_names, child_ids, child_labels, before_children if subparsers else -1, actions)
        return index

    visit(parser, ())
    if remaining:
        raise ValueError("Unmatched path hints: {!r}".format(sorted(remaining)))
    return contexts


def _metadata(contexts, namespace):
    cases = []
    values = []
    for index, context in enumerate(contexts):
        names = ("flags", "flag_ids", "positionals", "child_names", "children", "child_labels")
        lines = [_array(namespace + name, getattr(context, name)) for name in names]
        lines.append(namespace + "before_children=" + str(context.before_children))
        fields = ("dest", "minimum", "maximum", "repeat", "visible", "groups", "hint")
        lines.extend(_array(namespace + name, (getattr(action, name) for action in context.actions)) for name in fields)
        cases.append("        {})\n            {}\n            ;;".format(index, "\n            ".join(lines)))
        for action_id, action in enumerate(context.actions):
            if action.choices:
                values.append("        {}:{}) {} ;;".format(index, action_id, _array(namespace + "static", action.choices)))
    return "\n".join(cases), "\n".join(values)


def render_bash(parser, *, command, path_arguments=None, hook=None):
    """Render a Bash script for an existing parser without parsing arguments.

    Path hints map (canonical subcommand tuple, argument destination) to
    "file" or "directory". An optional named Bash hook can adjust literal
    candidates using the completion context documented in the package guide.
    """
    if not isinstance(parser, argparse.ArgumentParser):
        raise TypeError("Expected an argparse.ArgumentParser")
    if not isinstance(command, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*", command):
        raise ValueError("Expected a literal command basename")
    if hook is not None and (not isinstance(hook, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", hook)):
        raise ValueError("Expected a Bash function name")
    paths = {} if path_arguments is None else dict(path_arguments)
    for key, hint in paths.items():
        if not isinstance(key, tuple) or len(key) != 2 or not isinstance(key[0], tuple) or not all(isinstance(part, str) for part in key[0]) or not isinstance(key[1], str):
            raise ValueError("Path hint keys must contain a subcommand tuple and an argument destination")
        if hint not in ("file", "directory"):
            raise ValueError("Path hints must be 'file' or 'directory'")
    namespace = "_la_dev_completion_" + hashlib.sha256(command.encode("ascii")).hexdigest()[:16] + "_"
    contexts, values = _metadata(_inspect(parser, paths), namespace)
    trim_empty, cluster_equals = _argparse_rules()
    replacements = {
        "__ac_": namespace,
        "@CONTEXTS@": contexts,
        "@VALUES@": values,
        "@COMMAND@": shlex.quote(command),
        "@HOOK@": shlex.quote(hook or ""),
        "@TRIM_EMPTY@": str(trim_empty),
        "@CLUSTER_EQUALS@": str(cluster_equals),
    }
    return re.sub(r"__ac_|@(?:CONTEXTS|VALUES|COMMAND|HOOK|TRIM_EMPTY|CLUSTER_EQUALS)@", lambda match: replacements[match[0]], _bash.RUNTIME)
