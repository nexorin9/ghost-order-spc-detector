#!/bin/bash
# Install shell completions for Ghost Order SPC Detector
# Usage: source install_completions.sh   (for bash/zsh)
#        source install_completions.fish  (for fish)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# Detect shell
if [[ -n "$BASH_VERSION" ]]; then
    SHELL="bash"
elif [[ -n "$ZSH_VERSION" ]]; then
    SHELL="zsh"
elif [[ -n "$FISH_VERSION" ]]; then
    SHELL="fish"
else
    SHELL="unknown"
fi

echo "Installing completions for $SHELL..."

# Set up environment to run the CLI
export PYTHONPATH="$PROJECT_ROOT"

if [[ "$SHELL" == "bash" ]]; then
    # Bash: use Click's shell_complete mechanism
    # The standard approach is to eval the output of the CLI with _<CMD>_COMPLETE env var
    COMPLETION_SCRIPT=$(_GHOST_ORDER_SPC_COMPLETE=bash_source python "$PROJECT_ROOT/src/__main__.py" 2>/dev/null)
    if [[ -n "$COMPLETION_SCRIPT" ]]; then
        COMPLETION_FILE="${HOME}/.ghost-order-spc-completion.bash"
        echo "$COMPLETION_SCRIPT" > "$COMPLETION_FILE"
        echo "Bash completions installed to: $COMPLETION_FILE"
        echo "Add to your .bashrc: source $COMPLETION_FILE"
    else
        echo "Could not generate bash completions."
    fi
elif [[ "$SHELL" == "zsh" ]]; then
    COMPLETION_SCRIPT=$(_GHOST_ORDER_SPC_COMPLETE=zsh_source python "$PROJECT_ROOT/src/__main__.py" 2>/dev/null)
    if [[ -n "$COMPLETION_SCRIPT" ]]; then
        COMPLETION_FILE="${HOME}/.ghost-order-spc-completion.zsh"
        echo "$COMPLETION_SCRIPT" > "$COMPLETION_FILE"
        echo "Zsh completions installed to: $COMPLETION_FILE"
        echo "Add to your .zshrc: source $COMPLETION_FILE"
    else
        echo "Could not generate zsh completions."
    fi
elif [[ "$SHELL" == "fish" ]]; then
    COMPLETION_SCRIPT=$(_GHOST_ORDER_SPC_COMPLETE=fish_source python "$PROJECT_ROOT/src/__main__.py" 2>/dev/null)
    if [[ -n "$COMPLETION_SCRIPT" ]]; then
        COMPLETION_FILE="${HOME}/.config/fish/completions/ghost-order-spc.fish"
        mkdir -p "$(dirname "$COMPLETION_FILE")"
        echo "$COMPLETION_SCRIPT" > "$COMPLETION_FILE"
        echo "Fish completions installed to: $COMPLETION_FILE"
    else
        echo "Could not generate fish completions."
    fi
else
    echo "Unsupported shell: $SHELL"
    echo "Supported: bash, zsh, fish"
fi