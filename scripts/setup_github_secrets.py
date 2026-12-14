"""Standalone helper to push local secrets to GitHub Actions via `gh secret set`."""

from ai_academy.cli import setup_github

if __name__ == "__main__":
    setup_github(repo=None)
