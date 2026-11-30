#!/usr/bin/env bash
set -e

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
SKILLS_DIR="$REPO_DIR/skills"
PUBLIC_REMOTE_URL="https://github.com/olwg199/hawk-skills.git"
SSH_PUSH_REMOTE_URL="git@github.com:olwg199/hawk-skills.git"

GREEN='\033[0;32m'
NC='\033[0m'

ok()   { echo -e "${GREEN}  ✓${NC} $1"; }

CLAUDE_COMMANDS_MANIFEST="$HOME/.hawk-skills-claude-commands"

skill_exists() {
    [ -f "$SKILLS_DIR/$1/SKILL.md" ]
}

skill_name_from_target() {
    local target="$1"
    local rest

    case "$target" in
        "$SKILLS_DIR"/*)
            rest="${target#"$SKILLS_DIR"/}"
            ;;
        "$SKILLS_DIR"//*)
            rest="${target#"$SKILLS_DIR"//}"
            ;;
        *)
            return 1
            ;;
    esac

    rest="${rest#/}"
    printf '%s\n' "${rest%%/*}"
}

remove_stale_skill_links() {
    local link_dir="$1"
    local link target skill_name

    [ -d "$link_dir" ] || return

    for link in "$link_dir"/*; do
        [ -L "$link" ] || continue

        target=$(readlink "$link")
        skill_name=$(skill_name_from_target "$target" || true)
        [ -n "$skill_name" ] || continue

        if ! skill_exists "$skill_name"; then
            rm "$link"
        fi
    done
}

remove_legacy_copied_commands() {
    local commands_dir="$1"
    local command_path

    [ -d "$commands_dir" ] || return

    # TODO(next-commit): remove this temporary prefix migration cleanup.
    # One-time migration for old unprefixed and h-prefixed skill commands.
    for skill_name in quick-review hawk-skills-update h-quick-review h-skills-update; do
        command_path="$commands_dir/$skill_name.md"
        [ -f "$command_path" ] || continue
        [ -L "$command_path" ] && continue

        if grep -Eq "^name: ($skill_name|Hawk Quick Review|Hawk Skills Update)$" "$command_path"; then
            rm "$command_path"
        fi
    done
}

remove_claude_command_mirrors() {
    local commands_dir="$1"
    local link target skill_name command_path

    remove_stale_skill_links "$commands_dir"

    [ -d "$commands_dir" ] || return

    for link in "$commands_dir"/*; do
        [ -L "$link" ] || continue

        target=$(readlink "$link")
        skill_name=$(skill_name_from_target "$target" || true)
        [ -n "$skill_name" ] || continue

        rm "$link"
    done

    # TODO(next-commit): remove this copied mirror cleanup after one migration cycle.
    for skill_dir in "$SKILLS_DIR"/*/; do
        [ -f "$skill_dir/SKILL.md" ] || continue
        skill_name=$(basename "$skill_dir")
        command_path="$commands_dir/$skill_name.md"
        [ -f "$command_path" ] || continue
        [ -L "$command_path" ] && continue

        if grep -q "^name: $skill_name$" "$command_path"; then
            rm "$command_path"
        fi
    done

    if [ -f "$CLAUDE_COMMANDS_MANIFEST" ]; then
        while IFS= read -r skill_name; do
            [ -n "$skill_name" ] || continue
            command_path="$commands_dir/$skill_name.md"
            [ -f "$command_path" ] || continue
            [ -L "$command_path" ] && continue
            rm "$command_path"
        done < "$CLAUDE_COMMANDS_MANIFEST"
    fi

    rm -f "$CLAUDE_COMMANDS_MANIFEST"
}

save_repo_path() {
    echo "$REPO_DIR" > ~/.hawk-skills-repo
    ok "repo path saved to ~/.hawk-skills-repo"
}

normalize_origin_remote() {
    if ! git -C "$REPO_DIR" rev-parse --git-dir >/dev/null 2>&1; then
        return
    fi

    local origin_url
    origin_url=$(git -C "$REPO_DIR" remote get-url origin 2>/dev/null || true)

    case "$origin_url" in
        git@github.com:olwg199/hawk-skills.git|ssh://git@github.com/olwg199/hawk-skills.git)
            git -C "$REPO_DIR" remote set-url origin "$PUBLIC_REMOTE_URL"
            git -C "$REPO_DIR" remote set-url --push origin "$SSH_PUSH_REMOTE_URL"
            ok "origin fetch switched to HTTPS; push preserved over SSH"
            ;;
    esac
}

set_directory_link() {
    local path="$1"
    local target="$2"

    if [ -e "$path" ] && [ ! -L "$path" ]; then
        echo "Refusing to replace non-link directory: $path" >&2
        exit 1
    fi

    ln -snf "$target" "$path"
}

install_claude_code() {
    echo "Installing for Claude Code..."
    mkdir -p ~/.claude/commands ~/.claude/skills
    remove_stale_skill_links "$HOME/.claude/skills"
    remove_legacy_copied_commands "$HOME/.claude/commands"

    if $NO_CLAUDE_COMMANDS; then
        remove_claude_command_mirrors "$HOME/.claude/commands"
    else
        remove_stale_skill_links "$HOME/.claude/commands"
    fi

    installed_commands=()
    for skill_dir in "$SKILLS_DIR"/*/; do
        [ -f "$skill_dir/SKILL.md" ] || continue
        skill_name=$(basename "$skill_dir")
        if ! $NO_CLAUDE_COMMANDS; then
            installed_commands+=("$skill_name")
            ln -sf "$skill_dir/SKILL.md" ~/.claude/commands/"$skill_name.md"
            ok "command: /$skill_name"
        fi
        set_directory_link "$HOME/.claude/skills/$skill_name" "$skill_dir"
        ok "skill:   /$skill_name (agent + slash command)"
    done

    if $NO_CLAUDE_COMMANDS; then
        rm -f "$CLAUDE_COMMANDS_MANIFEST"
    else
        printf '%s\n' "${installed_commands[@]}" > "$CLAUDE_COMMANDS_MANIFEST"
    fi
}

install_skill_links() {
    local agent_name="$1"
    local target_skills_dir="$2"
    local skill_dir skill_name

    echo "Installing for $agent_name..."
    mkdir -p "$target_skills_dir"
    remove_stale_skill_links "$target_skills_dir"

    for skill_dir in "$SKILLS_DIR"/*/; do
        [ -f "$skill_dir/SKILL.md" ] || continue
        skill_name=$(basename "$skill_dir")
        set_directory_link "$target_skills_dir/$skill_name" "$skill_dir"
        ok "skill: /$skill_name"
    done
}

has_claude_code() {
    [ -d "$HOME/.claude" ] || [ -f "$HOME/.claude.json" ] || command -v claude >/dev/null 2>&1
}

has_codex() {
    [ -d "$HOME/.codex" ] || [ -d "/Applications/Codex.app" ] || [ -d "$HOME/Applications/Codex.app" ] || command -v codex >/dev/null 2>&1
}

has_antigravity() {
    [ -d "$HOME/.gemini" ] || [ -d "/Applications/Antigravity.app" ] || [ -d "$HOME/Applications/Antigravity.app" ] || command -v agy >/dev/null 2>&1 || command -v antigravity >/dev/null 2>&1
}

usage() {
    echo "Usage: $0 [--all] [--no-claude-commands | --claude-commands]"
    echo ""
    echo "  (default)             Detect installed agents (Claude Code, Codex, Antigravity) and install into each"
    echo "  --all                 Install into all agent directories even if an agent is not detected yet"
    echo "  --no-claude-commands  Remove and skip legacy Claude command mirrors (default)"
    echo "  --claude-commands     Install legacy Claude command mirrors for older Claude Code versions"
}

INSTALL_ALL=false
NO_CLAUDE_COMMANDS=true
CLAUDE_COMMANDS=false
EXPLICIT_NO_CLAUDE_COMMANDS=false

for arg in "$@"; do
    case $arg in
        --all)         INSTALL_ALL=true ;;
        --no-claude-commands) NO_CLAUDE_COMMANDS=true; EXPLICIT_NO_CLAUDE_COMMANDS=true ;;
        --claude-commands)    CLAUDE_COMMANDS=true; NO_CLAUDE_COMMANDS=false ;;
        --help|-h)    usage; exit 0 ;;
        *) echo "Unknown option: $arg"; usage; exit 1 ;;
    esac
done

if $EXPLICIT_NO_CLAUDE_COMMANDS && $CLAUDE_COMMANDS; then
    echo "Use only one of --no-claude-commands or --claude-commands"
    exit 1
fi

INSTALL_CLAUDE=false
INSTALL_CODEX=false
INSTALL_ANTIGRAVITY=false

if $INSTALL_ALL; then
    INSTALL_CLAUDE=true
    INSTALL_CODEX=true
    INSTALL_ANTIGRAVITY=true
else
    has_claude_code && INSTALL_CLAUDE=true
    has_codex       && INSTALL_CODEX=true
    has_antigravity && INSTALL_ANTIGRAVITY=true
fi

if ! $INSTALL_CLAUDE && ! $INSTALL_CODEX && ! $INSTALL_ANTIGRAVITY; then
    echo "No supported agents detected (Claude Code, Codex, Antigravity). Run with --all to install anyway."
    exit 1
fi

save_repo_path
normalize_origin_remote
if $INSTALL_CLAUDE; then install_claude_code; else echo "Skipping Claude Code (not detected)."; fi
if $INSTALL_CODEX; then install_skill_links "Codex CLI" "$HOME/.codex/skills"; else echo "Skipping Codex CLI (not detected)."; fi
if $INSTALL_ANTIGRAVITY; then install_skill_links "Antigravity" "$HOME/.gemini/config/skills"; else echo "Skipping Antigravity (not detected)."; fi

echo ""
echo "Done. Restart your agent session to pick up new skills."
