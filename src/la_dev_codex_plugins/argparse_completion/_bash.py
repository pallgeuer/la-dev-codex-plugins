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

# Retain expansion markers on completed words as well as the current word.
__ac_words()
{
    local line=$1 value='' raw='' quote='' ch next present=0 i expansion=0 tilde=0 tick=$'\x60'
    __ac_words=(); __ac_expansions=(); __ac_tildes=()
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
        elif [[ $ch == "$tick" || ( $ch == \$ && ( $next == '(' || $next == '{' ) ) ]]; then
            return 1
        elif [[ $ch == \$ ]]; then
            expansion=1; value+=$ch; present=1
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
                    if ((present)); then __ac_words+=("$value"); __ac_expansions+=("$expansion"); __ac_tildes+=("$tilde"); fi
                    raw=''; value=''; present=0; expansion=0; tilde=0
                    ;;
                ';'|'|'|'&'|$'\n')
                    __ac_words=(); __ac_expansions=(); __ac_tildes=(); raw=''; value=''; present=0; expansion=0; tilde=0
                    ;;
                '<'|'>'|'('|')') return 1 ;;
                '~') if ((!present)); then tilde=1; fi; value+=$ch; present=1 ;;
                '#') if ((!present)); then return 1; fi; value+=$ch ;;
                '*'|'?'|'['|'{'|'}'|'!') expansion=1; value+=$ch; present=1 ;;
                *) value+=$ch; present=1 ;;
            esac
        fi
    done
    __ac_literal=$value
    __ac_raw=$raw
    __ac_quote=$quote
    __ac_expansion=$expansion
    __ac_word_tilde=$tilde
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
    __ac_need=${__ac_minimum[id]}
    __ac_room=${__ac_maximum[id]}
    ((__ac_need >= 0)) || return 1
    __ac_pending=$id
    __ac_has_value=0
    if ((has_value)); then
        ((__ac_need <= 1 && __ac_room != 0)) || return 1
        __ac_record "$id" "$value"
        __ac_pending=-1
    elif ((__ac_room == 0)); then
        __ac_record "$id" ''
        __ac_pending=-1
    fi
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
            if (( __ac_maximum[__ac_id] != 0 )); then
                __ac_lead=${word:0:${#word}-${#tail}}
                if ((@CLUSTER_EQUALS@)) && [[ $tail == =* ]]; then
                    __ac_lead+='='
                    tail=${tail:1}
                fi
                __ac_value=$tail
                break
            fi
            __ac_cluster+=("$__ac_id")
        done
    else
        return 1
    fi
    (( __ac_minimum[__ac_id] >= 0 && __ac_minimum[__ac_id] <= 1 && __ac_maximum[__ac_id] != 0 ))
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

__ac_offer_paths()
{
    local item prefix=$completion_value home_prefix='' tilde_prefix=\~/
    if [[ ! $__ac_value_lead && $__ac_current_raw == "$tilde_prefix"* && ${HOME-} ]]; then
        home_prefix=$HOME/
        prefix=$home_prefix${prefix:2}
    fi
    while IFS= read -r -d '' item; do
        if [[ $home_prefix ]]; then item=$tilde_prefix${item#"$home_prefix"}; fi
        if ((!completion_end_options)) && [[ ! $__ac_value_lead && $item == -* ]]; then item=./$item; fi
        completion_candidates+=("$item")
    done < <(__ac_find_paths "$prefix" "$__ac_path_hint")
}

__ac_bounds()
{
    local pos id min=0 max=0
    __ac_mins=(0); __ac_maxs=(0)
    for ((pos=__ac_pos; pos<__ac_limit; pos++)); do
        id=${__ac_positionals[pos]}
        ((__ac_minimum[id] >= 0)) || break
        min=$((min+__ac_minimum[id]))
        if ((max < 0 || __ac_maximum[id] < 0)); then max=-1; else max=$((max+__ac_maximum[id])); fi
        __ac_mins+=("$min"); __ac_maxs+=("$max")
    done
}

# On argparse versions that trim empty matches before an option, keep the trailing zero-width actions available.
__ac_trim_empty()
{
    local matched=$1 count=$2 required=${__ac_mins[$1]} i id length last=0
    for ((i=0; i<matched; i++)); do
        id=${__ac_positionals[__ac_pos+i]}
        required=$((required-__ac_minimum[id]))
        length=$((count-required))
        if ((__ac_maximum[id] >= 0 && __ac_maximum[id] < length)); then length=${__ac_maximum[id]}; fi
        count=$((count-length))
        if ((length)); then last=$((i+1)); fi
    done
    __ac_pos=$((__ac_pos+last))
}

# A completed run consumes the longest prefix of actions that can match, reserving a word for a reachable subparser.
__ac_boundary()
{
    local closed=$1 count=${#__ac_segment[@]} matched=0 min max offset i
    __ac_child_word=-1
    if ((!count)); then return 0; fi
    __ac_bounds
    for ((i=1; i<${#__ac_mins[@]} && __ac_mins[i]<=count; i++)); do
        matched=$i
    done
    min=${__ac_mins[matched]}; max=${__ac_maxs[matched]}
    if ((__ac_pos+matched == __ac_before_children && min < count && (closed || (max >= 0 && max < count)))); then
        offset=$((count-1))
        if ((max >= 0 && max < offset)); then offset=$max; fi
        __ac_child_word=${__ac_segment[offset]}
    elif ((closed)); then
        ((max < 0 || count <= max)) || return 1
        if ((@TRIM_EMPTY@)); then __ac_trim_empty "$matched" "$count"; else __ac_pos=$((__ac_pos+matched)); fi
    fi
    return 0
}

# Keep one dynamic context and use literal suggestions when multiple contexts are viable.
__ac_remember()
{
    local id=$1 lead=$2 frame=$__ac_node:$__ac_from:$completion_end_options
    if [[ ! $__ac_frame || ( $__ac_frame == "$frame" && ! $__ac_site && $id != -1 ) ]]; then
        __ac_frame=$frame
        __ac_saved_path=("${completion_path[@]}")
        __ac_saved_names=("${completion_seen_names[@]}")
        __ac_saved_values=("${completion_seen_values[@]}")
        __ac_saved_end=$completion_end_options
    elif [[ $__ac_frame != "$frame" ]]; then
        __ac_ambiguous=1
    fi
    if ((id >= 0)); then
        if [[ ! $__ac_site ]]; then
            __ac_site=$frame:$id
            __ac_saved_dest=${__ac_dest[id]}
            __ac_value_lead=$lead
            __ac_path_hint=${__ac_hint[id]}
        elif [[ $__ac_site != "$frame:$id" || $__ac_value_lead != "$lead" ]]; then
            __ac_ambiguous=1
        fi
    fi
    return 0
}

__ac_offer_value()
{
    local id=$1 lead=$2 item
    __ac_remember "$id" "$lead"
    __ac_values "$__ac_node" "$id"
    for item in "${__ac_static[@]}"; do
        if [[ ! $lead ]] && ((!completion_end_options)) && __ac_option_like "$item"; then continue; fi
        __ac_candidates+=("$lead$item")
    done
}

# Use the shortest run that reaches the current word for each matching prefix; longer runs allocate more words to earlier actions.
__ac_offer_positionals()
{
    local count=${#__ac_segment[@]} path_only=$1 length child=-1 after allowed min max total before i j id item children=0
    local sites=() values=()
    __ac_bounds
    length=$((${#__ac_mins[@]}-1))
    if ((__ac_pos+length == __ac_before_children)); then
        child=$length
        __ac_mins+=("$((__ac_mins[length]+1))"); __ac_maxs+=(-1)
        length=$((length+1))
    fi
    for ((i=1; i<=length; i++)); do
        min=${__ac_mins[i]}; max=${__ac_maxs[i]}
        allowed=-1
        if ((i<length)); then allowed=$((__ac_mins[i+1]-1)); fi
        if ((i<length && (allowed<min || allowed<=count))); then continue; fi
        for ((j=0; j<i; j++)); do
            if [[ ${sites[j]-} ]]; then continue; fi
            if ((j != child)); then
                id=${__ac_positionals[__ac_pos+j]}
                ((__ac_maximum[id] != 0)) || continue
            fi
            ((__ac_maxs[j+1] < 0 || count < __ac_maxs[j+1])) || continue
            after=$((min-__ac_mins[j+1]))
            total=$((count+1+after))
            if ((total<min)); then total=$min; fi
            if (( (allowed >= 0 && total > allowed) || (max >= 0 && total > max) )); then continue; fi
            before=$((total-min+__ac_mins[j]))
            if ((__ac_maxs[j] >= 0 && before > __ac_maxs[j])); then before=${__ac_maxs[j]}; fi
            if ((before <= count && (j != child || before == count))); then sites[j]=1; fi
        done
    done
    for j in "${!sites[@]}"; do
        if ((j == child)); then
            if ((!path_only)); then
                __ac_remember -1 ''
                for item in "${__ac_child_names[@]}"; do
                    if ((!completion_end_options)) && __ac_option_like "$item"; then continue; fi
                    __ac_candidates+=("$item")
                    if [[ $item == "$__ac_current"* ]]; then children=1; fi
                done
            fi
        else
            values+=("${__ac_positionals[__ac_pos+j]}")
        fi
    done
    if ((path_only)); then
        if ((${#values[@]} == 1)) && [[ ${__ac_hint[${values[0]}]} ]]; then __ac_remember "${values[0]}" ''; fi
    else
        if ((children && ${#values[@]})); then __ac_ambiguous=1; fi
        for id in "${values[@]}"; do __ac_offer_value "$id" ''; done
        if ((__ac_maxs[length] < 0 || count <= __ac_maxs[length])); then __ac_remember -1 ''; fi
    fi
    return 0
}

__ac_offer_options()
{
    local i item id flag_prefix=0
    if ((completion_end_options)); then return 0; fi
    for i in "${!__ac_flags[@]}"; do
        item=${__ac_flags[i]}
        if [[ $item == "$__ac_current"* ]]; then
            flag_prefix=1
            if __ac_available "${__ac_flag_ids[i]}"; then __ac_candidates+=("$item"); fi
        fi
    done
    if ((!flag_prefix)) && __ac_option_word "$__ac_current" && [[ $__ac_lead ]]; then
        for id in "${__ac_cluster[@]}"; do __ac_used[id]=1; done
        if __ac_available "$__ac_id"; then __ac_offer_value "$__ac_id" "$__ac_lead"; fi
    else
        __ac_remember -1 ''
    fi
}

__ac_finish_option()
{
    ((__ac_need == 0)) || return 1
    if ((!__ac_has_value)); then __ac_record "$__ac_pending" ''; fi
    __ac_pending=-1
}

__ac_current_option()
{
    local flag
    __ac_option_word "$__ac_current" && return 0
    for flag in "${__ac_flags[@]}"; do [[ $flag != "$__ac_current"* ]] || return 0; done
    return 1
}

__ac_scan()
{
    local mode=$1 __ac_from=$2 __ac_node=0 __ac_pos __ac_limit __ac_child_word __ac_segment __ac_mins __ac_maxs
    local __ac_pending __ac_need __ac_room __ac_has_value __ac_used __ac_id __ac_lead __ac_value __ac_cluster
    local __ac_flags __ac_flag_ids __ac_positionals __ac_child_names __ac_children __ac_child_labels
    local __ac_before_children __ac_dest __ac_minimum __ac_maximum __ac_repeat __ac_visible __ac_groups __ac_hint __ac_static
    local completion_path=() completion_seen_names=() completion_seen_values=() completion_end_options=0
    local i word closed path_only=0
    while :; do
        __ac_context "$__ac_node"
        __ac_limit=${#__ac_positionals[@]}
        if ((__ac_before_children >= 0)); then __ac_limit=$__ac_before_children; fi
        __ac_pos=0; __ac_pending=-1; __ac_segment=(); __ac_used=(); completion_end_options=0
        for ((i=__ac_from; i<__ac_count; i++)); do
            word=${__ac_words[i]}
            if ((__ac_pending >= 0)); then
                if __ac_option_like "$word"; then
                    __ac_finish_option || return 0
                else
                    __ac_record "$__ac_pending" "$word"
                    __ac_has_value=1
                    if ((__ac_need > 0)); then __ac_need=$((__ac_need-1)); fi
                    if ((__ac_room > 0)); then __ac_room=$((__ac_room-1)); fi
                    if ((!__ac_room)); then __ac_pending=-1; fi
                    continue
                fi
            fi
            if ((!completion_end_options)); then
                if [[ $word == -- ]]; then completion_end_options=1; continue; fi
                if __ac_option_like "$word"; then
                    __ac_boundary 1 || return 0
                    if ((__ac_child_word >= 0)); then
                        __ac_next_child "${__ac_words[__ac_child_word]}" || return 0
                        __ac_from=$((__ac_child_word+1))
                        continue 2
                    fi
                    __ac_segment=()
                    __ac_consume_option "$word" || return 0
                    continue
                fi
            fi
            __ac_segment+=("$i")
        done

        if ((__ac_pending >= 0)); then
            if [[ $mode == option ]]; then
                if [[ $__ac_current ]] && __ac_current_option; then
                    __ac_finish_option || return 0
                else
                    ((!__ac_need)) || return 0
                fi
                __ac_offer_options
            elif __ac_option_like "$__ac_current"; then
                __ac_current_option && return 0
                if [[ ${__ac_hint[__ac_pending]} ]]; then __ac_remember "$__ac_pending" ''; fi
            else
                __ac_offer_value "$__ac_pending" ''
            fi
            return 0
        fi
        closed=0
        if [[ $mode == option ]] && ((!completion_end_options)); then closed=1; fi
        __ac_boundary "$closed" || return 0
        if ((__ac_child_word >= 0)); then
            __ac_next_child "${__ac_words[__ac_child_word]}" || return 0
            __ac_from=$((__ac_child_word+1))
            continue
        fi
        if [[ $mode == option ]]; then
            __ac_offer_options
        else
            if ((!completion_end_options)) && __ac_option_like "$__ac_current"; then
                __ac_current_option && return 0
                path_only=1
            fi
            __ac_offer_positionals "$path_only"
        fi
        return 0
    done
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

__ac_replacement_span()
{
    local __ac_words __ac_expansions __ac_tildes __ac_raw __ac_literal __ac_quote __ac_expansion __ac_word_tilde
    local kept tilde_prefix=\~
    [[ $__ac_current_raw == *"$__ac_fragment" ]] || return 1
    kept=${__ac_current_raw:0:${#__ac_current_raw}-${#__ac_fragment}}
    __ac_words "$kept" || return 1
    ((!__ac_expansion && !__ac_word_tilde)) && [[ $kept != "$tilde_prefix"* ]] || return 1
    __ac_kept=$kept
    __ac_prefix=$__ac_literal
    __ac_reply_quote=$__ac_quote
    return 0
}

__ac_main()
{
    local IFS=$' \t\n' LC_COLLATE=C
    local __ac_words __ac_expansions __ac_tildes __ac_raw __ac_literal __ac_quote __ac_expansion __ac_word_tilde
    local completion_command=@COMMAND@ completion_path=() completion_seen_names=() completion_seen_values=() completion_end_options=0
    local completion_destination='' completion_value='' completion_candidates=()
    local __ac_hook=@HOOK@ __ac_fragment=${2-} __ac_line=${COMP_LINE:0:COMP_POINT} __ac_after=${COMP_LINE:COMP_POINT:1}
    local __ac_count __ac_start=0 __ac_i __ac_current __ac_current_raw __ac_kept __ac_prefix __ac_reply_quote __ac_reply
    local __ac_frame='' __ac_site='' __ac_ambiguous=0 __ac_candidates=() __ac_saved_path __ac_saved_names __ac_saved_values
    local __ac_saved_dest='' __ac_saved_end __ac_path_hint='' __ac_value_lead='' __ac_dedup=0 __ac_tilde_prefix=\~/
    local __ac_item __ac_candidate __ac_final __ac_matches=() __ac_first='' __ac_common='' __ac_unique=1 __ac_seen=$'\n'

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
    ((!__ac_expansions[__ac_start])) || return 0
    for ((__ac_i=__ac_start+1; __ac_i<__ac_count; __ac_i++)); do
        ((!__ac_expansions[__ac_i] && !__ac_tildes[__ac_i])) || return 0
    done
    # Readline can keep a quote opener or the part before a word break such as : or =.
    __ac_replacement_span || return 0
    if [[ ! $__ac_current || $__ac_current == -* ]]; then __ac_scan option "$((__ac_start+1))"; fi
    __ac_scan value "$((__ac_start+1))"
    if ((__ac_expansion)) || { ((__ac_word_tilde)) && [[ $__ac_current_raw != "$__ac_tilde_prefix"* ]]; }; then __ac_ambiguous=1; fi

    completion_value=$__ac_current
    completion_candidates=("${__ac_candidates[@]}")
    if ((__ac_ambiguous)); then
        __ac_value_lead=''; __ac_path_hint=''
        __ac_dedup=1
    elif [[ $__ac_frame ]]; then
        completion_path=("${__ac_saved_path[@]}")
        completion_seen_names=("${__ac_saved_names[@]}")
        completion_seen_values=("${__ac_saved_values[@]}")
        completion_end_options=$__ac_saved_end
        # The optional hook reads this variable.
        # shellcheck disable=SC2034
        completion_destination=$__ac_saved_dest
        if [[ $__ac_value_lead ]]; then
            completion_value=${__ac_current#"$__ac_value_lead"}
            completion_candidates=()
            for __ac_item in "${__ac_candidates[@]}"; do completion_candidates+=("${__ac_item#"$__ac_value_lead"}"); done
        fi
        if [[ $__ac_path_hint ]]; then __ac_offer_paths; fi
        if [[ $__ac_hook ]] && declare -F "$__ac_hook" >/dev/null; then
            "$__ac_hook" || return 0
            __ac_dedup=1
        fi
    fi

    for __ac_item in "${completion_candidates[@]}"; do
        [[ $__ac_item && $__ac_item != *[[:cntrl:]]* ]] || continue
        if [[ $__ac_item != "$completion_value"* ]]; then
            [[ $__ac_path_hint && $__ac_item == "./$completion_value"* ]] || continue
        fi
        __ac_candidate=$__ac_value_lead$__ac_item
        [[ $__ac_candidate == "$__ac_prefix"* ]] || continue
        if ((__ac_dedup)); then
            [[ $__ac_seen != *$'\n'"$__ac_candidate"$'\n'* ]] || continue
            __ac_seen+=$__ac_candidate$'\n'
        fi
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
    local __ac_tilde=0 __ac_next
    if [[ $__ac_path_hint && $__ac_current_raw == "$__ac_tilde_prefix"* && ! $__ac_kept ]]; then
        __ac_tilde=1
    fi
    for __ac_candidate in "${__ac_matches[@]}"; do
        __ac_final=$__ac_unique
        if [[ $__ac_path_hint && $__ac_candidate == */ ]]; then __ac_final=0; fi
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
