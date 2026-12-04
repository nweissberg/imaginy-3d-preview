#!/bin/bash
set -u

export PATH="/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"

PUBLISH="${HOME}/Documents/Python/imaginy-3d-preview"
REPO="nweissberg/imaginy-3d-preview"

pause_on_exit() {
    echo ""
    read -r -p "Press Enter to close this window..."
}
trap pause_on_exit EXIT

step() {
    echo ""
    echo "============================================================"
    echo "STEP $1: $2"
    echo "============================================================"
}

step 1 "Verify Git and GitHub CLI"
command -v git >/dev/null 2>&1 || { echo "git is not installed."; exit 1; }
if ! command -v gh >/dev/null 2>&1; then
    brew install gh || { echo "Could not install gh."; exit 1; }
fi

step 2 "Authenticate with GitHub"
if ! gh auth status -h github.com >/dev/null 2>&1; then
    gh auth login -h github.com -p https -w || { echo "GitHub login failed."; exit 1; }
fi
gh auth setup-git >/dev/null 2>&1 || true

step 3 "Open the Imaginy 3D Preview repository"
if [[ ! -d "$PUBLISH/.git" ]]; then
    git clone "https://github.com/$REPO.git" "$PUBLISH" || { echo "Could not clone $REPO."; exit 1; }
fi
cd "$PUBLISH"
if [[ -d .git/rebase-merge || -d .git/rebase-apply ]]; then
    echo "Clearing an unfinished rebase..."
    git rebase --abort || rm -rf .git/rebase-merge .git/rebase-apply
fi
git checkout main
git fetch origin main
if ! git rebase origin/main; then
    echo "Rebase conflict. Keeping this repository's README and continuing..."
    git checkout --theirs -- README.md 2>/dev/null || true
    git add README.md
    GIT_EDITOR=true git rebase --continue || { echo "Could not finish rebase."; exit 1; }
fi
if [[ -n "$(git status --porcelain)" ]]; then
    git add .
    git commit -m "Update Imaginy 3D Preview" || true
fi

step 4 "Push main"
git push -u origin main || { echo "Could not push main."; exit 1; }
echo "Pushed https://github.com/$REPO"
echo "GitHub Actions builds the Windows setup, Ubuntu package, and macOS installer,"
echo "then publishes them on the Releases page."
echo "Actions: https://github.com/$REPO/actions"
echo "Release: https://github.com/$REPO/releases"
