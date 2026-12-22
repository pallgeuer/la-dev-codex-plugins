"""Public renderer metadata and Bash behavior."""

import argparse
import os
import pty
import select
import shutil
import subprocess
import time

import pytest

from la_dev_codex_plugins import argparse_completion


def parser_fixture(sentinel):
    parser = argparse.ArgumentParser()

    def convert(value):
        sentinel.touch()
        return value

    parser.add_argument("--mode", "-m", choices=("fast", "slow"))
    parser.add_argument("-p", type=convert)
    parser.add_argument("--tag", action="append")
    parser.add_argument("--hidden", help=argparse.SUPPRESS)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--quiet", "-q", action="store_true")
    group.add_argument("--verbose", "-v", action="count")
    children = parser.add_subparsers()
    archive = children.add_parser("archive", aliases=("ar",))
    archive_list = archive.add_subparsers().add_parser("list")
    archive_list.add_argument("--all", action="store_true")
    archive_list.add_argument("item", choices=("A B", "foo:bar", "foo=bar", "Bang!!", "Men's", 'Two"quoted', "caf\u00e9", "Dollar$1"))
    data = children.add_parser("data")
    data_list = data.add_subparsers().add_parser("list")
    data_list.add_argument("--details", action="store_true")
    data_list.add_argument("--config-dir")
    data_list.add_argument("item", nargs="?")
    return parser


def render(tmp_path, hook=None):
    command = "sample-tool"
    script = tmp_path / "completion.bash"
    path_arguments = {(("data", "list"), "config_dir"): "directory", (("data", "list"), "item"): "file"}
    script.write_text(argparse_completion.render_bash(parser_fixture(tmp_path / "ran-type"), command=command, path_arguments=path_arguments, hook=hook), encoding="utf-8")
    return script


def bash_executable():
    bash = os.environ.get("ARGPARSE_COMPLETION_TEST_BASH") or shutil.which("bash")
    if bash is None:
        pytest.skip("Bash is required for completion fixtures")
    return bash


def replies(script, line, fragment, hook="", command="sample-tool", point=None):
    bash = bash_executable()
    call = (
        """
source "$1" || exit
"""
        + hook
        + """
COMP_LINE=$2
COMP_POINT=$3
COMP_TYPE=63
read -r _ _ _ _ handler _ <<< "$(complete -p -- "$5")"
"$handler" "$5" "$4"
if (( ${#COMPREPLY[@]} )); then printf '%s\\0' "${COMPREPLY[@]}"; fi
"""
    )
    out = subprocess.run(
        [bash, "--noprofile", "--norc", "-c", call, "fixture", str(script), line, str(len(line) if point is None else point), fragment, command],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
        timeout=5,
        cwd=str(script.parent),
    )
    assert out.stderr == b""
    return [word.decode("utf-8") for word in out.stdout.split(b"\0") if word]


def test_nested_alias_and_distinct_contexts(tmp_path):
    script = render(tmp_path)
    assert replies(script, "sample-tool ar li", "li") == ["list "]
    assert replies(script, "sample-tool ar list --a", "--a") == ["--all "]
    assert replies(script, "sample-tool data list --a", "--a") == []
    assert replies(script, "sample-tool data list --de", "--de") == ["--details "]
    assert replies(script, "sample-tool --option --hidden --", "--") == []
    assert replies(script, "sample-tool --mode --hidden ar li", "li") == []
    assert replies(script, "sample-tool --hidden private ar list --a", "--a") == ["--all "]
    assert replies(script, "UNUSED=1 /usr/bin/sample-tool ar list --a", "--a") == ["--all "]


def test_option_values_repeatability_and_boundaries(tmp_path):
    script = render(tmp_path)
    assert replies(script, "sample-tool --mode=fa", "fa") == ["fast "]
    assert replies(script, "sample-tool --mode fa", "fa") == ["fast "]
    assert replies(script, "sample-tool -p10 ar list A", "A") == ["A\\ B "]
    assert replies(script, "sample-tool -q --ver", "--ver") == []
    assert replies(script, "sample-tool -vv --ver", "--ver") == ["--verbose "]
    assert replies(script, "sample-tool --tag value --ta", "--ta") == ["--tag "]
    assert replies(script, "sample-tool ar list A\\ B f", "f") == []
    assert replies(script, "sample-tool ar list -- f", "f") == ["foo:bar", "foo=bar"]
    assert replies(script, "sample-tool --mode $(echo fast) ar", "ar") == []
    assert not (tmp_path / "ran-type").exists()


def test_paths_and_literal_fragments(tmp_path):
    script = render(tmp_path)
    (tmp_path / "Config names").mkdir()
    (tmp_path / "File names").touch()
    assert replies(script, "sample-tool data list --config-dir=Con", "Con") == ["Config\\ names/"]
    assert replies(script, 'sample-tool data list --config-dir="Con', "Con") == ["Config names/"]
    assert replies(script, "sample-tool data list File", "File") == ["File\\ names "]
    assert replies(script, "sample-tool ar list foo:ba", "ba") == ["bar "]
    assert replies(script, "sample-tool ar list foo=ba", "ba") == ["bar "]
    assert replies(script, "sample-tool ar list foo\\:ba", "foo\\:ba") == ["foo:bar "]
    line = "sample-tool ar list caf\u00e9 trailing"
    assert replies(script, line, "caf\u00e9", point=len("sample-tool ar list caf\u00e9")) == ["caf\u00e9 "]


def test_hook_and_distinct_scripts(tmp_path):
    script = render(tmp_path, "add_choices")
    hook = """add_choices() {
        [[ $completion_destination == item && ${completion_path[*]} == 'data list' ]] || return 0
        [[ ${completion_seen_names[0]} == config_dir && ${completion_seen_values[0]} == 'some dir' ]] || return 1
        completion_candidates+=('Dynamically added')
    }
    """
    assert replies(script, 'sample-tool data list --config-dir="some dir" Dy', "Dy", hook) == ["Dynamically\\ added "]
    other = tmp_path / "other.bash"
    parser = argparse.ArgumentParser()
    parser.add_argument("--other")
    other.write_text(argparse_completion.render_bash(parser, command="sample_tool"), encoding="utf-8")
    before = 'source "{}"'.format(other)
    assert replies(script, "sample-tool --mo", "--mo", before) == ["--mode "]
    assert replies(other, "sample_tool --ot", "--ot", 'source "{}"'.format(script), command="sample_tool") == ["--other "]


def test_fixed_and_optional_option_values(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("--pair", nargs=2, choices=("one", "two"))
    parser.add_argument("--switch", nargs="?", choices=("safe", "quick"))
    parser.add_argument("--flag", action="store_true")
    parser.add_argument("target", nargs="?", choices=("here", "there"))
    script = tmp_path / "completion.bash"
    first_render = argparse_completion.render_bash(parser, command="sample-tool")
    assert argparse_completion.render_bash(parser, command="sample-tool") == first_render
    script.write_text(first_render, encoding="utf-8")
    assert replies(script, "sample-tool --pair one tw", "tw") == ["two "]
    assert replies(script, "sample-tool --pair one --flag h", "h") == []
    assert replies(script, "sample-tool --pair one two h", "h") == ["here "]
    assert replies(script, "sample-tool --switch q", "q") == ["quick "]
    assert replies(script, "sample-tool --switch --fl", "--fl") == ["--flag "]
    assert replies(script, "sample-tool --switch --flag h", "h") == ["here "]


def test_unsupported_arity_and_invalid_hints(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("--remaining", nargs=argparse.REMAINDER)
    script = fixture_script(tmp_path, parser)
    assert replies(script, "sample-tool --remaining a --", "--") == []
    with pytest.raises(ValueError, match="Bash function name"):
        argparse_completion.render_bash(parser, command="sample-tool", hook="echo unsafe")
    with pytest.raises(ValueError, match="Unmatched path hints"):
        argparse_completion.render_bash(parser, command="sample-tool", path_arguments={(("missing",), "argument"): "file"})


def read_completion(script, line, *, keys="\t\n", home=None):
    """Drive Readline and collect the arguments received by a harmless probe."""
    master, slave = pty.openpty()
    bash = bash_executable()
    env = dict(os.environ, HISTFILE="/dev/null", PS1="READY> ", TERM="dumb")
    if home is not None:
        env["HOME"] = str(home)
    process = subprocess.Popen([bash, "--noprofile", "--norc", "-i"], stdin=slave, stdout=slave, stderr=slave, env=env, cwd=str(script.parent))
    os.close(slave)

    def wait_for(needle):
        data = b""
        expires = time.monotonic() + 4
        while needle not in data and time.monotonic() < expires:
            if select.select([master], [], [], 0.05)[0]:
                data += os.read(master, 8192)
        assert needle in data, data
        return data

    try:
        wait_for(b"READY> ")
        command = """source ./completion.bash; sample-tool() { printf 'RE%s\n' SULT; printf 'ARG=<%s>\n' "$@"; }; printf 'FIX%s\n' TURE\n"""
        os.write(master, command.encode())
        wait_for(b"FIXTURE")
        os.write(master, (line + keys).encode())
        data = wait_for(b"RESULT")
        while not data.endswith(b"READY> ") and select.select([master], [], [], 0.2)[0]:
            data += os.read(master, 8192)
        return [row[5:-1].decode("utf-8") for row in data.splitlines() if row.startswith(b"ARG=<")]
    finally:
        process.terminate()
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=1)
        os.close(master)


@pytest.mark.parametrize(
    ("prefix", "expected"),
    [
        ("A", "A B"),
        ('"A', "A B"),
        ("'Men", "Men's"),
        ('"Two', 'Two"quoted'),
        ('"Bang', "Bang!!"),
        ("foo:b", "foo:bar"),
        ("foo=b", "foo=bar"),
        ("caf", "caf\u00e9"),
        ('"Dollar', "Dollar$1"),
    ],
)
def test_readline_delivers_literal_values(tmp_path, prefix, expected):
    script = render(tmp_path)
    assert read_completion(script, "sample-tool archive list " + prefix) == ["archive", "list", expected]


def fixture_script(tmp_path, parser, **kwargs):
    script = tmp_path / "completion.bash"
    script.write_text(argparse_completion.render_bash(parser, command="sample-tool", **kwargs), encoding="utf-8")
    return script


def test_attachment_grammar_and_optional_hook(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("-v", action="count")
    parser.add_argument("-m", choices=("fast", "slow"))
    parser.add_argument("-more", action="store_true")
    parser.add_argument("-1", action="store_true")
    parser.add_argument("--switch", nargs="?", choices=("safe", "quick"))
    parser.add_argument("--pair", nargs=2, choices=("one", "two"))
    parser.add_argument("--name")
    parser.add_argument("--check", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--left", action="store_true")
    group.add_argument("--right", choices=("fast", "slow"))
    script = fixture_script(tmp_path, parser, hook="require_seen")
    callback = """require_seen() {
        choices=(foreign)
        if [[ $completion_value == --ch ]]; then
            [[ ${completion_seen_names[*]} == '1 switch name' && ${completion_seen_values[1]} == '' ]] || return 1
        fi
    }
    """
    assert replies(script, "sample-tool -1 --switch --name '-a b' --ch", "--ch", callback) == ["--check "]
    assert replies(script, "sample-tool -mo", "-mo") == ["-more "]
    assert replies(script, "sample-tool -m=fa", "fa") == ["fast "]
    assert replies(script, "sample-tool -vmfa", "-vmfa") == ["-vmfast "]
    assert replies(script, "sample-tool --pair=one tw", "tw") == []
    assert replies(script, "sample-tool --left --right=fa", "fa") == []
    optional = replies(script, "sample-tool --switch ", "")
    assert {"--check", "quick"} <= set(optional)


def test_argparse_positional_boundaries(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("--flag", action="store_true")
    parser.add_argument("files", nargs="+")
    script = fixture_script(tmp_path, parser)
    assert "--flag" in replies(script, "sample-tool ", "")
    (tmp_path / "extra file").touch()
    script = fixture_script(tmp_path, parser, path_arguments={((), "files"): "file"})
    assert replies(script, "sample-tool earlier ext", "ext") == ["extra\\ file "]

    parser = argparse.ArgumentParser()
    parser.add_argument("scope", nargs="?")
    child = parser.add_subparsers().add_parser("run")
    child.add_argument("--verbose", action="store_true")
    script = fixture_script(tmp_path, parser)
    assert replies(script, "sample-tool ru", "ru") == ["run "]
    for prefix in ("run", "here -- run"):
        assert replies(script, "sample-tool " + prefix + " --ver", "--ver") == ["--verbose "]

    parser = argparse.ArgumentParser()
    parser.add_argument("number", choices=(-12, -13), type=int)
    script = fixture_script(tmp_path, parser)
    assert replies(script, "sample-tool -1", "-1") == ["-12", "-13"]


def test_preserves_shell_match_state(tmp_path):
    parser = argparse.ArgumentParser()
    children = parser.add_subparsers()
    children.add_parser("read").add_argument("--lower")
    children.add_parser("Read").add_argument("--letter")
    script = fixture_script(tmp_path, parser)
    setup = """shopt -s nocasematch
[[ A1 =~ ([A-Z])([0-9]) ]]
verify_shell() {
    shopt -q nocasematch && [[ ${BASH_REMATCH[1]} == A && ${BASH_REMATCH[2]} == 1 ]] || printf 'shell state changed' >&2
}
trap verify_shell EXIT
"""
    assert replies(script, "sample-tool Read --le", "--le", setup) == ["--letter "]
    assert replies(script, "sample-tool Read --lo", "--lo", setup) == []


def test_readline_path_quotes_and_tilde(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    script = fixture_script(tmp_path, parser, path_arguments={((), "path"): "file"})
    fake_home = tmp_path / "home"
    literal_tilde = tmp_path / "~"
    literal_tilde.mkdir()
    fake_home.mkdir()
    (literal_tilde / "Here literal").touch()
    (fake_home / "Here home").touch()
    (tmp_path / "Men's file").touch()
    (tmp_path / "Slash\\with space").touch()
    assert read_completion(script, "sample-tool '~/H", home=fake_home) == ["~/Here literal"]
    assert read_completion(script, r"sample-tool \~/H", home=fake_home) == ["~/Here literal"]
    assert read_completion(script, "sample-tool ~/H", home=fake_home) == [str(fake_home / "Here home")]
    assert read_completion(script, r"sample-tool Men\'s") == ["Men's file"]
    assert read_completion(script, r"sample-tool Slash\\w") == ["Slash\\with space"]


def test_readline_declines_an_unsafe_replacement(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("choice", choices=("fast", "ab$", "ab!", "*:target"))
    script = fixture_script(tmp_path, parser)
    # The unmodified prefix must not gain a partial escape or quote.
    assert read_completion(script, "sample-tool ab") == ["ab"]
    # Leave an existing suffix alone while editing in the middle of a word.
    assert read_completion(script, "sample-tool faX", keys="\x02\t\n") == ["faX"]
    assert read_completion(script, 'sample-tool "fa XYZ"', keys="\x02" * 5 + "\t\n") == ["fa XYZ"]
    # Decline when word breaks leave wildcard syntax outside the replaced text.
    assert replies(script, "sample-tool *:tar", "tar") == []


@pytest.mark.parametrize("arity", ["?", "*", "+"])
def test_positional_runs_reserve_required_values(tmp_path, arity):
    parser = argparse.ArgumentParser()
    parser.add_argument("--flag", action="store_true")
    parser.add_argument("prefix", nargs=arity, choices=("group", "general"), default="group")
    parser.add_argument("final", choices=("goal", "gloss"))
    script = fixture_script(tmp_path, parser)
    if arity in ("?", "*"):
        assert parser.parse_args(["goal", "--flag"]).final == "goal"
        assert replies(script, "sample-tool g", "g") == ["group", "general", "goal", "gloss"]
    else:
        assert replies(script, "sample-tool g", "g") == ["group", "general"]
    assert parser.parse_args(["group", "goal", "--flag"]).final == "goal"
    assert read_completion(script, "sample-tool group go") == ["group", "goal"]
    assert replies(script, "sample-tool group goal --flag g", "g") == []
    if arity == "?":
        assert replies(script, "sample-tool group g", "g") == ["goal", "gloss"]
    else:
        assert replies(script, "sample-tool group g", "g") == ["group", "general", "goal", "gloss"]


def test_fixed_width_groups_across_option_boundaries(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("--flag", action="store_true")
    parser.add_argument("pair", nargs=2, choices=("one", "two"))
    parser.add_argument("target", choices=("target",))
    script = fixture_script(tmp_path, parser)
    assert parser.parse_args(["one", "two", "--flag", "target"]).pair == ["one", "two"]
    assert replies(script, "sample-tool one tw", "tw") == ["two "]
    assert replies(script, "sample-tool one two --flag tar", "tar") == ["target "]
    assert replies(script, "sample-tool one --flag tw", "tw") == []


@pytest.mark.parametrize("arity", ["*", "+"])
def test_variable_option_values_and_boundaries(tmp_path, arity):
    parser = argparse.ArgumentParser()
    parser.add_argument("--item", "-i", nargs=arity, choices=("one", "two", "-12"))
    parser.add_argument("--flag", action="store_true")
    parser.add_argument("target", choices=("target",))
    script = fixture_script(tmp_path, parser, hook="check_seen")
    hook = """check_seen() {
        if [[ $completion_value == tar ]]; then
            [[ ${completion_seen_names[*]} == 'item item flag' && ${completion_seen_values[0]} == one && ${completion_seen_values[1]} == -12 ]]
        fi
    }
    """
    expected = ["--flag "] if arity == "*" else []
    assert replies(script, "sample-tool --item --fl", "--fl") == expected
    assert parser.parse_args(["--item", "one", "-12", "--flag", "target"]).item == ["one", "-12"]
    assert replies(script, "sample-tool --item one -1", "-1") == ["-12 "]
    assert replies(script, "sample-tool --item one -12 --flag tar", "tar", hook) == ["target "]
    assert parser.parse_args(["--item=one", "target"]).item == ["one"]
    assert replies(script, "sample-tool --item=one tar", "tar") == ["target "]
    assert replies(script, "sample-tool -ione tar", "tar") == ["target "]
    assert read_completion(script, "sample-tool --item=on") == ["--item=one"]
    assert read_completion(script, "sample-tool --item one -- tar") == ["--item", "one", "--", "target"]


def test_subparser_assignment_uses_greedy_boundary_and_canonical_aliases(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("scope", nargs="*")
    child = parser.add_subparsers().add_parser("run", aliases=("r",))
    child.add_argument("--select", action="store_true")
    nested = child.add_subparsers().add_parser("list", aliases=("ls",))
    nested.add_argument("final", choices=("goal",))
    script = fixture_script(tmp_path, parser, hook="canonical")
    hook = """canonical() {
        if [[ $completion_destination == final ]]; then
            [[ ${completion_path[*]} == 'run list' ]]
        fi
    }
    """
    assert parser.parse_args(["scope", "r", "--select", "ls", "goal"]).final == "goal"
    assert replies(script, "sample-tool scope r --select ls go", "go", hook) == ["goal "]
    assert replies(script, "sample-tool scope r --se", "--se") == ["--select "]
    with pytest.raises(SystemExit):
        parser.parse_args(["scope", "r", "ls", "--select"])
    assert replies(script, "sample-tool scope r ls --se", "--se") == []


def test_ambiguous_values_use_static_choices_without_hook_or_paths(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("optional", nargs="?")
    parser.add_argument("value", choices=("match",))
    script = fixture_script(tmp_path, parser, path_arguments={((), "optional"): "file"}, hook="record_call")
    (tmp_path / "maybe").touch()
    hook = "record_call() { printf 'called' > hook-called; }"
    assert replies(script, "sample-tool ma", "ma", hook) == ["match "]
    assert not (tmp_path / "hook-called").exists()
    assert replies(script, "sample-tool earlier ma", "ma", hook) == ["match "]
    assert (tmp_path / "hook-called").exists()


def test_equivalent_static_suggestions_from_many_optional_runs(tmp_path):
    parser = argparse.ArgumentParser()
    for index in range(60):
        parser.add_argument("group_{}".format(index), nargs="?", choices=("shared",))
    parser.add_argument("final", choices=("shared",))
    script = fixture_script(tmp_path, parser)
    assert replies(script, "sample-tool " + "shared " * 20 + "sh", "sh") == ["shared "]


def test_completed_expansions_decline_context_sensitive_completion(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory")
    parser.add_argument("value", choices=("target",))
    script = fixture_script(tmp_path, parser, hook="record_call")
    hook = "record_call() { printf 'called' > hook-called; }"
    for expanded in ("$ROOT", '"$ROOT"', "work*", "{left,right}", "~/data", "data[12]"):
        assert replies(script, "sample-tool --directory " + expanded + " tar", "tar", hook) == []
        assert not (tmp_path / "hook-called").exists()
    for literal in ("'$ROOT'", r"\$ROOT", "'work*'", "'~/data'"):
        assert replies(script, "sample-tool --directory " + literal + " tar", "tar") == ["target "]


def test_readline_disambiguates_option_like_paths(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", dest="file", nargs="+")
    parser.add_argument("--default-input", dest="file", action="store_const", const=())
    parser.add_argument("path", nargs="*")
    script = fixture_script(tmp_path, parser, path_arguments={((), "file"): "file", ((), "path"): "file"})
    (tmp_path / "-local file").touch()
    for line, expected in (
        ("sample-tool -loc", ["./-local file"]),
        ("sample-tool --input -loc", ["--input", "./-local file"]),
        ("sample-tool --input=-loc", ["--input=-local file"]),
        ("sample-tool -- -loc", ["--", "-local file"]),
    ):
        args = read_completion(script, line)
        assert args == expected
        parser.parse_args(args)


@pytest.mark.parametrize("arity", ["?", "*"])
def test_trailing_empty_positional_matches_generating_argparse(tmp_path, arity):
    parser = argparse.ArgumentParser()
    parser.add_argument("head")
    parser.add_argument("tail", nargs=arity, choices=("target",), default="target")
    parser.add_argument("--flag", action="store_true")
    script = fixture_script(tmp_path, parser)
    _, extras = parser.parse_known_args(["head", "--flag", "target"])
    expected = [] if extras else ["target "]
    assert replies(script, "sample-tool head --flag tar", "tar") == expected


def test_greedy_positionals_offer_only_reachable_choices(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("first", nargs="?", choices=("apple",))
    parser.add_argument("second", nargs="?", choices=("banana",))
    script = fixture_script(tmp_path, parser)
    assert replies(script, "sample-tool ban", "ban") == []
    assert replies(script, "sample-tool apple ban", "ban") == ["banana "]
    assert parser.parse_args(["apple", "banana"]).second == "banana"

    parser = argparse.ArgumentParser()
    parser.add_argument("first", nargs="?")
    parser.add_argument("second", nargs="?")
    script = fixture_script(tmp_path, parser, path_arguments={((), "first"): "file"})
    (tmp_path / "available").touch()
    assert replies(script, "sample-tool av", "av") == ["available "]


def test_static_value_completion_keeps_its_argument_role(tmp_path):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--values", nargs="*", choices=("--enable",))
    parser.add_argument("--enable", help=argparse.SUPPRESS, action="store_true")
    script = fixture_script(tmp_path, parser)
    assert replies(script, "sample-tool --values -", "-") == []
    assert read_completion(script, "sample-tool --values -") == ["--values", "-"]
    args = read_completion(script, "sample-tool --values=--ena")
    parsed = parser.parse_args(args)
    assert parsed.values == ["--enable"]
    assert not parsed.enable


def test_pending_option_and_explicit_attachment_keep_own_hook_context(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("--files", nargs="?")
    parser.add_argument("--output")
    parser.add_argument("--number", nargs="?", type=int, choices=(-12,))
    parser.add_argument("--many", nargs="*")
    parser.add_argument("--flag", action="store_true")
    script = fixture_script(tmp_path, parser, path_arguments={((), "files"): "file", ((), "output"): "file"}, hook="verify_context")
    (tmp_path / "local").touch()
    hook = """verify_context() {
        case $completion_value in
            loc) [[ $completion_destination == output && ${completion_seen_names[*]} == files && ${completion_seen_values[0]} == '' ]] ;;
            -1) [[ $completion_destination == number && ${#completion_seen_names[@]} == 0 ]] ;;
            --fl) [[ ! $completion_destination && ${completion_seen_names[*]} == many && ${completion_seen_values[0]} == '' ]] ;;
            *) return 1 ;;
        esac
    }
    """
    assert replies(script, "sample-tool --files --output=loc", "loc", hook) == ["local "]
    assert replies(script, "sample-tool --number -1", "-1", hook) == ["-12 "]
    assert replies(script, "sample-tool --many --fl", "--fl", hook) == ["--flag "]


def test_clustered_equals_matches_generating_argparse(tmp_path):
    parser = argparse.ArgumentParser()
    parser.add_argument("-v", action="store_true")
    parser.add_argument("-i", nargs="+", choices=("one", "=one"))
    parser.add_argument("-j", nargs=2, choices=("one", "two"))
    parser.add_argument("--flag", action="store_true")
    script = fixture_script(tmp_path, parser, hook="check_seen")
    assigned = parser.parse_args(["-vi=one"]).i[0]
    hook = (
        """check_seen() {
        if [[ $completion_value == --fl ]]; then
            [[ ${completion_seen_names[*]} == 'v i' && ${completion_seen_values[1]} == '%s' ]]
        fi
    }
    """
        % assigned
    )
    assert replies(script, "sample-tool -vi=on", "on", hook) == ["one "]
    assert replies(script, "sample-tool -vi=one --fl", "--fl", hook) == ["--flag "]
    assert replies(script, "sample-tool -vj one tw", "tw", hook) == ["two "]


def test_tilde_command_and_unresolved_home_suffix(tmp_path, monkeypatch):
    parser = argparse.ArgumentParser()
    parser.add_argument("--flag", action="store_true")
    parser.add_argument("--input")
    script = fixture_script(tmp_path, parser, path_arguments={((), "input"): "file"}, hook="called")
    (tmp_path / "$PROJECT").touch()
    monkeypatch.setenv("HOME", str(tmp_path))
    hook = "called() { printf called > hook-called; }"
    assert replies(script, "~/bin/sample-tool --fl", "--fl", hook) == ["--flag "]
    assert (tmp_path / "hook-called").exists()
    (tmp_path / "hook-called").unlink()
    assert replies(script, "sample-tool --input ~/$PRO", "~/$PRO", hook) == []
    assert replies(script, "sample-tool --input ~/file$PRO:tag", "tag", hook) == []
    assert not (tmp_path / "hook-called").exists()
