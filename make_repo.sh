#!/bin/bash
# make_repo.sh
# Usage: ./make_repo.sh <github-username> <repo-name>
# Requires: gh CLI (https://cli.github.com/) and git configured with your account

if [ "$#" -ne 2 ]; then
  echo "Usage: $0 <github-username> <repo-name>"
  exit 1
fi

GITHUB_USER="$1"
REPO_NAME="$2"

# initialize git repo
git init
git add .
git commit -m "Initial commit: Career Personality Analyzer"

# create remote repo via gh (must be authenticated)
if command -v gh >/dev/null 2>&1; then
  echo "Creating GitHub repo via gh..."
  gh repo create "${GITHUB_USER}/${REPO_NAME}" --public --source=. --remote=origin --push
else
  echo "gh CLI not found. Please create a repo on GitHub manually, then run these commands:"
  echo "  git remote add origin https://github.com/${GITHUB_USER}/${REPO_NAME}.git"
  echo "  git branch -M main"
  echo "  git push -u origin main"
fi

echo "Repository setup complete."
echo "Next steps:"
echo "  - Connect repo to Streamlit Cloud (share.streamlit.io) and set app path to app.py"
echo "  - Update app.py API_URL with your deployed API endpoint"
