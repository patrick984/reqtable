#!/usr/bin/env bash
# Checks that the self-hosted runner user has the tools the claude-implement workflow
# needs to work on reqtable, and installs the ones that need no root.
#
# Run it as the runner user:  sudo -u ghrunner -H bash scripts/setup-runner.sh
# It changes nothing outside that user's home. Run it again any time; it only fills gaps.
set -uo pipefail

RUFF_VERSION=0.17.5 # keep in step with .github/workflows/tests.yml
TOOLS_DIR="$HOME/.local/share/reqtable-runner"
BIN_DIR="$HOME/.local/bin"

missing_apt=()
problems=0

ok() { printf '  ok    %s\n' "$*"; }
bad() {
	printf '  MISS  %s\n' "$*"
	problems=$((problems + 1))
}

need_cmd() { # command, apt package, why
	if command -v "$1" >/dev/null 2>&1; then
		ok "$1 ($3)"
	else
		bad "$1 ($3)"
		missing_apt+=("$2")
	fi
}

echo "Runner user: $(id -un)"
echo
echo "System tools (need root to install):"
need_cmd bash bash "runs the workflow steps"
need_cmd git git "checkout, commits, tests"
need_cmd curl curl "installs the Claude Code CLI"
need_cmd unzip unzip "setup-bun unpacks Bun"
need_cmd gh gh "opens the PR and comments on the issue"
need_cmd ssh-keygen openssh-client "sign-off tests"
need_cmd node nodejs "report JavaScript tests"

if command -v python3 >/dev/null 2>&1; then
	if python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
		ok "python3 $(python3 -c 'import platform; print(platform.python_version())') (reqtable needs 3.10+)"
	else
		bad "python3 is older than 3.10"
		missing_apt+=(python3)
	fi
	if python3 -c 'import ensurepip, venv' >/dev/null 2>&1; then
		ok "python3 venv (holds ruff)"
	else
		bad "python3 venv (holds ruff)"
		missing_apt+=(python3-venv)
	fi
else
	bad "python3 (reqtable needs 3.10+)"
	missing_apt+=(python3 python3-venv)
fi

echo
echo "User tools (installed here if missing):"
installed_ruff() { "$BIN_DIR/ruff" --version 2>/dev/null | awk '{print $2}'; }
if [ "$(installed_ruff)" = "$RUFF_VERSION" ]; then
	ok "ruff $RUFF_VERSION"
elif python3 -c 'import ensurepip, venv' >/dev/null 2>&1; then
	echo "  ...   installing ruff $RUFF_VERSION into $TOOLS_DIR"
	if python3 -m venv --clear "$TOOLS_DIR" &&
		"$TOOLS_DIR/bin/pip" install -q "ruff==$RUFF_VERSION" &&
		mkdir -p "$BIN_DIR" &&
		ln -sf "$TOOLS_DIR/bin/ruff" "$BIN_DIR/ruff" &&
		[ "$(installed_ruff)" = "$RUFF_VERSION" ]; then
		ok "ruff $RUFF_VERSION"
	else
		bad "ruff install failed"
	fi
else
	bad "ruff (install python3-venv first, then run this again)"
fi

echo
echo "Checks against GitHub:"
if command -v gh >/dev/null 2>&1; then
	if gh api rate_limit --jq .rate.limit >/dev/null 2>&1 ||
		curl -fsS -o /dev/null https://api.github.com/zen; then
		ok "api.github.com is reachable"
	else
		bad "api.github.com is not reachable"
	fi
fi
if git ls-remote https://github.com/michael-denyer/pstack-claude.git HEAD >/dev/null 2>&1; then
	ok "github.com git is reachable (pstack fetch)"
else
	bad "cannot reach github.com over git"
fi

echo
if [ ${#missing_apt[@]} -gt 0 ]; then
	echo "Ask an admin to run:"
	echo "  sudo apt-get install -y $(printf '%s\n' "${missing_apt[@]}" | sort -u | tr '\n' ' ')"
	echo "then run this script again."
fi
if [ "$problems" -eq 0 ]; then
	echo "All set: the runner has what claude-implement needs."
	exit 0
fi
echo "$problems problem(s) found."
exit 1
