"""Bash runtime source for rendered argparse completions."""

RUNTIME = r"""# Generated argparse completion for @COMMAND@.
__ac_context()
{
    case "$1" in
@CONTEXTS@
    esac
}

__ac_values()
{
    __ac_static=()
    case "$1:$2" in
@VALUES@
    esac
}

# Lex only literal words. Separators reset the current command. Shell
# expansions and redirections leave the context unavailable.
__ac_words()
{
    local line=$1 value='' raw='' quote='' ch next present=0 i expansion=0 tick=$'\x60'
    __ac_words=()
    for ((i=0; i<${#line}; i++)); do
        ch=${line:i:1}
        next=${line:i+1:1}
        raw+=$ch
        if [[ $ch == \\ && $quote != "'" ]]; then
            present=1
            if [[ $next && ( $quote != '"' || $next == "$tick" || $next == [\\\"\$$'\n'] ) ]]; then
                raw+=$next
                [[ $next == $'\n' ]] || value+=$next
                i=$((i+1))
            else
                value+=$ch
            fi
        elif [[ $quote == "'" ]]; then
            if [[ $ch == "$quote" ]]; then quote=''; else value+=$ch; fi
        elif [[ $ch == \$ || $ch == "$tick" ]]; then
            return 1
        elif [[ $quote ]]; then
            if [[ $ch == "$quote" ]]; then
                quote=''
            else
                [[ $ch != '!' ]] || expansion=1
                value+=$ch
            fi
        else
            case $ch in
                "'"|'"') quote=$ch; present=1 ;;
                ' '|$'\t')
                    if ((present)); then __ac_words+=("$value"); fi
                    raw=''; value=''; present=0; expansion=0
                    ;;
                ';'|'|'|'&'|$'\n')
                    __ac_words=(); raw=''; value=''; present=0; expansion=0
                    ;;
                '<'|'>'|'('|')') return 1 ;;
                '*'|'?'|'['|'{'|'}'|'!') expansion=1; value+=$ch; present=1 ;;
                *) value+=$ch; present=1 ;;
            esac
        fi
    done
    __ac_literal=$value
    __ac_raw=$raw
    __ac_quote=$quote
    __ac_expansion=$expansion
    return 0
}

__ac_option()
{
    local i
    __ac_id=-1
    for i in "${!__ac_flags[@]}"; do
        if [[ ${__ac_flags[i]} == "$1" ]]; then
            __ac_id=${__ac_flag_ids[i]}
            return 0
        fi
    done
    return 1
}

__ac_record()
{
    completion_seen_names+=("${__ac_dest[$1]}")
    completion_seen_values+=("$2")
}

__ac_start_option()
{
    local id=$1 has_value=$2 value=$3
    __ac_used[id]=1
    __ac_left=${__ac_arity[id]}
    ((__ac_left >= -1)) || return 1
    if ((has_value)); then
        ((__ac_left != 0)) || return 1
        __ac_record "$id" "$value"
        if ((__ac_left > 0)); then __ac_left=$((__ac_left-1)); else __ac_left=0; fi
    elif ((__ac_left == 0)); then
        __ac_record "$id" ''
    fi
    __ac_pending=$id
    return 0
}

# Use patterns instead of regexes to preserve the calling shell's BASH_REMATCH.
__ac_assignment()
{
    local name=${1%%=*}
    [[ $1 == *=* && $name && $name != [0-9]* && $name != *[!a-zA-Z0-9_]* ]]
}

__ac_negative_number()
{
    local digits=${1#-}
    [[ $1 == -* && $digits ]] || return 1
    if [[ $digits == *.* ]]; then
        [[ ${digits%%.*} != *[!0-9]* ]] || return 1
        digits=${digits#*.}
    fi
    [[ $digits && $digits != *[!0-9]* ]]
}

__ac_option_like()
{
    local flag
    [[ $1 == -* && $1 != '-' ]] || return 1
    __ac_option "${1%%=*}" && return 0
    [[ $1 != *' '* ]] || return 1
    __ac_negative_number "$1" || return 0
    for flag in "${__ac_flags[@]}"; do if __ac_negative_number "$flag"; then return 0; fi; done
    return 1
}

# Resolve both consumed and currently typed attached values with the same
# rules. Prior short flags in a cluster have no value of their own.
__ac_option_word()
{
    local word=$1 flag=${1%%=*} tail
    __ac_lead='' __ac_value='' __ac_cluster=()
    __ac_option "$word" && return 0
    if [[ $flag != "$word" ]] && __ac_option "$flag"; then
        __ac_lead=$flag=
        __ac_value=${word#*=}
    elif [[ $word == -[^-]?* ]]; then
        tail=${word:1}
        while [[ $tail ]]; do
            __ac_option "-${tail:0:1}" || return 1
            tail=${tail:1}
            [[ $tail ]] || return 0
            if (( __ac_arity[__ac_id] != 0 )); then
                __ac_lead=${word:0:${#word}-${#tail}}
                __ac_value=$tail
                break
            fi
            __ac_cluster+=("$__ac_id")
        done
    else
        return 1
    fi
    (( __ac_arity[__ac_id] == 1 || __ac_arity[__ac_id] == -1 ))
}

__ac_consume_option()
{
    local id
    __ac_option_word "$1" || return 1
    for id in "${__ac_cluster[@]}"; do __ac_start_option "$id" 0 '' || return 1; done
    if [[ $__ac_lead ]]; then
        __ac_start_option "$__ac_id" 1 "$__ac_value"
    else
        __ac_start_option "$__ac_id" 0 ''
    fi
}

__ac_next_child()
{
    local i
    for i in "${!__ac_child_names[@]}"; do
        if [[ ${__ac_child_names[i]} == "$1" ]]; then
            completion_path+=("${__ac_child_labels[i]}")
            __ac_node=${__ac_children[i]}
            __ac_context "$__ac_node"
            __ac_used=(); __ac_pos=0; __ac_pos_count=0; completion_end_options=0
            return 0
        fi
    done
    return 1
}

__ac_available()
{
    local id=$1 other group
    (( __ac_visible[id] )) || return 1
    if [[ ${__ac_used[id]-} ]] && (( ! __ac_repeat[id] )); then return 1; fi
    for other in "${!__ac_used[@]}"; do
        [[ $id != "$other" ]] || continue
        for group in ${__ac_groups[id]}; do
            [[ " ${__ac_groups[other]} " != *" $group "* ]] || return 1
        done
    done
    return 0
}

# Expand only the final wildcard. Quoting the entire typed prefix lets a
# filename contain backslashes or quotes without a second round of decoding.
__ac_find_paths()
(
    local prefix=$1 hint=$2 item
    unset GLOBIGNORE
    set +f
    shopt -u failglob nocaseglob dotglob
    shopt -s nullglob
    for item in "$prefix"*; do
        [[ $item != *[[:cntrl:]]* && ( -e $item || -L $item ) ]] || continue
        if [[ -d $item ]]; then
            printf '%s\0' "${item%/}/"
        elif [[ $hint == file ]]; then
            printf '%s\0' "$item"
        fi
    done
)

__ac_offer_values()
{
    local id=$1 item prefix=$completion_value hint=${__ac_hint[$1]} home_prefix='' tilde_prefix=\~/
    __ac_values "$__ac_node" "$id"
    completion_candidates=("${__ac_static[@]}")
    if [[ $hint == file || $hint == directory ]]; then
        # A leading unquoted ~/ may be expanded in a separate shell word.
        # Attached values and quoted or escaped tildes are literal paths.
        if [[ $2 == "$tilde_prefix"* && ${HOME-} ]]; then
            home_prefix=$HOME/
            prefix=$home_prefix${prefix:2}
        fi
        while IFS= read -r -d '' item; do
            if [[ $home_prefix ]]; then item=$tilde_prefix${item#"$home_prefix"}; fi
            completion_candidates+=("$item")
        done < <(__ac_find_paths "$prefix" "$hint")
    fi
}

# The reply replaces only the Readline fragment. A quote or delimiter
# outside that fragment remains in the line.
__ac_reply()
{
    local value=$1 quote=$2 final=$3 ch i tick=$'\x60'
    __ac_reply=''
    for ((i=0; i<${#value}; i++)); do
        ch=${value:i:1}
        case $quote in
            "'")
                if [[ $ch == "'" ]]; then __ac_reply+="'\\''"; else __ac_reply+=$ch; fi
                ;;
            '"')
                case $ch in
                    [\\\"\$]|"$tick") __ac_reply+="\\$ch" ;;
                    '!') __ac_reply+="\"'!'\"" ;;
                    *) __ac_reply+=$ch ;;
                esac
                ;;
            *)
                case $ch in
                    [[:alnum:]_.,/+:=@%-]) __ac_reply+=$ch ;;
                    *) __ac_reply+="\\$ch" ;;
                esac
                ;;
        esac
    done
    if ((final)); then
        if [[ $quote ]]; then __ac_reply+=$quote; else __ac_reply+=' '; fi
    fi
}

__ac_format_reply()
{
    local part=${1:${#__ac_prefix}}
    if ((__ac_tilde)) && [[ $part == "$__ac_tilde_prefix"* ]]; then
        __ac_reply "${part:1}" "$__ac_reply_quote" "$2"
        __ac_reply="~$__ac_reply"
    else
        __ac_reply "$part" "$__ac_reply_quote" "$2"
    fi
}

__ac_main()
{
    local IFS=$' \t\n' LC_COLLATE=C
    local __ac_words __ac_raw __ac_literal __ac_quote __ac_expansion
    local __ac_flags __ac_flag_ids __ac_positionals __ac_child_names __ac_children __ac_child_labels
    local __ac_before_children __ac_dest __ac_arity __ac_repeat __ac_visible __ac_groups __ac_hint __ac_static
    local __ac_node=0 __ac_pos=0 __ac_pos_count=0 __ac_pending=-1 __ac_left=0 __ac_id __ac_used=()
    local __ac_lead __ac_value __ac_cluster
    local completion_command=@COMMAND@ completion_path=() completion_seen_names=() completion_seen_values=() completion_end_options=0
    local completion_destination='' completion_value='' completion_candidates=()
    local __ac_hook=@HOOK@ __ac_fragment=${2-} __ac_line=${COMP_LINE:0:COMP_POINT} __ac_after=${COMP_LINE:COMP_POINT:1}
    local __ac_i __ac_word __ac_count __ac_start=0 __ac_position __ac_value_id=-1 __ac_value_lead='' __ac_flag_choices=()
    local __ac_flag_prefix=0 __ac_current __ac_current_raw __ac_kept __ac_prefix __ac_reply_quote __ac_reply
    local __ac_item __ac_candidate __ac_final __ac_matches=() __ac_first='' __ac_common='' __ac_unique=1

    COMPREPLY=()
    case $__ac_after in ''|' '|$'\t'|';'|'|'|'&'|$'\n') ;; *) return 0 ;; esac
    __ac_words "$__ac_line" || return 0
    if [[ $__ac_after && ( $__ac_quote || $__ac_raw == *\\ ) ]]; then return 0; fi
    __ac_count=${#__ac_words[@]}
    ((__ac_count)) || return 0
    __ac_current=$__ac_literal
    __ac_current_raw=$__ac_raw
    while ((__ac_start<__ac_count)) && __ac_assignment "${__ac_words[__ac_start]}"; do __ac_start=$((__ac_start+1)); done
    ((__ac_start<__ac_count)) && [[ ${__ac_words[__ac_start]##*/} == "$completion_command" ]] || return 0
    __ac_context 0
    for ((__ac_i=__ac_start+1; __ac_i<__ac_count; __ac_i++)); do
        __ac_word=${__ac_words[__ac_i]}
        if ((__ac_left != 0)); then
            if __ac_option_like "$__ac_word"; then
                ((__ac_left == -1)) || return 0
                __ac_record "$__ac_pending" ''
                __ac_left=0
            else
                __ac_record "$__ac_pending" "$__ac_word"
                if ((__ac_left > 0)); then __ac_left=$((__ac_left-1)); else __ac_left=0; fi
                continue
            fi
        fi
        if ((!completion_end_options)); then
            if [[ $__ac_word == -- ]]; then completion_end_options=1; continue; fi
            if __ac_option_like "$__ac_word"; then
                __ac_consume_option "$__ac_word" || return 0
                continue
            fi
        fi
        if ((__ac_pos == __ac_before_children)); then
            __ac_next_child "$__ac_word" || return 0
            continue
        fi
        __ac_position=${__ac_positionals[__ac_pos]-}
        [[ $__ac_position ]] || return 0
        __ac_final=${__ac_arity[__ac_position]}
        ((__ac_final >= -1 && __ac_final != 0)) || return 0
        if ((__ac_final == -1 && __ac_pos+1 == __ac_before_children)) && __ac_next_child "$__ac_word"; then continue; fi
        __ac_pos_count=$((__ac_pos_count+1))
        if ((__ac_final == -1 || __ac_pos_count >= __ac_final)); then __ac_pos=$((__ac_pos+1)); __ac_pos_count=0; fi
    done

    completion_value=$__ac_current
    if ((!completion_end_options && __ac_left <= 0)) && [[ ! $__ac_current || $__ac_current == -* ]]; then
        for __ac_i in "${!__ac_flags[@]}"; do
            __ac_item=${__ac_flags[__ac_i]}
            if [[ $__ac_item == "$__ac_current"* ]]; then
                __ac_flag_prefix=1
                if __ac_available "${__ac_flag_ids[__ac_i]}"; then __ac_flag_choices+=("$__ac_item"); fi
            fi
        done
    fi
    if ((__ac_left > 0)) || { ((__ac_left == -1)) && ! __ac_option_like "$__ac_current"; }; then
        __ac_option_like "$__ac_current" && return 0
        __ac_value_id=$__ac_pending
    elif ((!completion_end_options && !__ac_flag_prefix)) && [[ $__ac_current == -* ]] && __ac_option_word "$__ac_current" && [[ $__ac_lead ]]; then
        for __ac_i in "${__ac_cluster[@]}"; do __ac_used[__ac_i]=1; done
        __ac_available "$__ac_id" || return 0
        __ac_value_id=$__ac_id
        __ac_value_lead=$__ac_lead
        completion_value=$__ac_value
    else
        if ((__ac_left == -1)); then __ac_record "$__ac_pending" ''; fi
        if ((completion_end_options)) || ! __ac_option_like "$__ac_current"; then
            __ac_position=${__ac_positionals[__ac_pos]-}
            if ((__ac_pos == __ac_before_children)) || { [[ $__ac_position ]] && (( __ac_pos+1 == __ac_before_children && __ac_arity[__ac_position] == -1 )); }; then
                __ac_flag_choices+=("${__ac_child_names[@]}")
            fi
            __ac_value_id=${__ac_position:--1}
        fi
    fi
    if ((__ac_value_id >= 0)) && (( __ac_arity[__ac_value_id] != 0 && __ac_arity[__ac_value_id] >= -1 )); then
        # The optional hook reads this variable.
        # shellcheck disable=SC2034
        completion_destination=${__ac_dest[__ac_value_id]}
        __ac_offer_values "$__ac_value_id" "$__ac_current_raw"
    fi
    completion_candidates=("${__ac_flag_choices[@]}" "${completion_candidates[@]}")
    if [[ $__ac_hook ]] && declare -F "$__ac_hook" >/dev/null; then "$__ac_hook" || return 0; fi

    # $2 is the Readline replacement fragment, which may omit a quoted
    # opener or the part before a word break such as : or =.
    [[ $__ac_current_raw == *"$__ac_fragment" ]] || return 0
    __ac_kept=${__ac_current_raw:0:${#__ac_current_raw}-${#__ac_fragment}}
    __ac_words "$__ac_kept" || return 0
    ((!__ac_expansion)) && [[ $__ac_kept != '~'* ]] || return 0
    __ac_prefix=$__ac_literal
    __ac_reply_quote=$__ac_quote
    for __ac_item in "${completion_candidates[@]}"; do
        [[ $__ac_item && $__ac_item != *[[:cntrl:]]* && $__ac_item == "$completion_value"* ]] || continue
        __ac_candidate=$__ac_value_lead$__ac_item
        [[ $__ac_candidate == "$__ac_prefix"* ]] || continue
        if [[ ! $__ac_first ]]; then
            __ac_first=$__ac_candidate
            __ac_common=$__ac_candidate
        elif [[ $__ac_candidate != "$__ac_first" ]]; then
            __ac_unique=0
            while [[ $__ac_candidate != "$__ac_common"* ]]; do __ac_common=${__ac_common%?}; done
        else
            continue
        fi
        __ac_matches+=("$__ac_candidate")
    done
    [[ $__ac_first ]] || return 0

    # Leave glob characters and quotes literal. Expand a typed, unquoted
    # leading tilde only in a filesystem hint and only for that same prefix.
    local __ac_tilde=0 __ac_tilde_prefix=\~/ __ac_next
    if ((__ac_value_id >= 0)) && [[ ${__ac_hint[__ac_value_id]} && $__ac_current_raw == "$__ac_tilde_prefix"* && ! $__ac_kept ]]; then
        __ac_tilde=1
    fi
    for __ac_candidate in "${__ac_matches[@]}"; do
        __ac_final=$__ac_unique
        if ((__ac_value_id >= 0)) && [[ ${__ac_hint[__ac_value_id]} && $__ac_candidate == */ ]]; then __ac_final=0; fi
        if ((__ac_final)) && [[ $__ac_reply_quote ]] && type compopt >/dev/null 2>&1; then
            compopt +o nospace 2>/dev/null || :
        fi
        __ac_format_reply "$__ac_candidate" "$__ac_final"
        COMPREPLY+=("$__ac_reply")
    done

    if ((!__ac_unique)) && [[ ${COMP_TYPE:-9} == 9 ]]; then
        # Bash 3.2 does not set COMP_TYPE. Keep its usual candidate list
        # unless Readline could extend beyond the actual literal prefix.
        __ac_format_reply "$__ac_common" 0
        __ac_next=${COMPREPLY[0]:${#__ac_reply}:1}
        [[ $__ac_next ]] || return 0
        for __ac_item in "${COMPREPLY[@]}"; do
            [[ ${__ac_item:${#__ac_reply}:1} == "$__ac_next" ]] || return 0
        done
        COMPREPLY=()
        if [[ $__ac_common != "$__ac_current" ]]; then COMPREPLY+=("$__ac_reply"); fi
    fi
    return 0
}

__ac_complete()
{
    local __ac_restore_case=0
    if shopt -q nocasematch; then shopt -u nocasematch; __ac_restore_case=1; fi
    __ac_main "$@"
    if ((__ac_restore_case)); then shopt -s nocasematch; fi
    return 0
}

complete -o nospace -F __ac_complete -- @COMMAND@
"""
