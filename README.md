# Podling

Podling is a small Kubernetes pod with a face. He lives on a GitHub profile card and follows your contribution graph.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/busy-dark.svg">
  <img alt="A profile card with a name on the left and Podling, a round blue pod with a sprout on his head, bouncing on the right beside two smaller copies of himself." src="examples/busy-light.svg" width="830">
</picture>

| Commits today | `kubectl get pod podling` | What he does |
|---|---|---|
| none, and none yesterday | `0/1 Pending` | sleeps |
| 1 to 3 | `1/1 Running` | bounces gently |
| 4 to 9 | `3/3 Running` | bounces, with two baby replicas |
| 10 or more | `5/5 Running` | jumps and waves, with four |

The seven pods under your name are the last seven days.

## Put him on your profile

Add this workflow to your profile repo (the one named after your username) as `.github/workflows/podling.yml`:

```yaml
name: podling
on:
  schedule:
    - cron: "23 */6 * * *"
  workflow_dispatch:
permissions:
  contents: write
jobs:
  podling:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: |
          docker run --rm -v "$PWD:/work" -w /work -e GITHUB_TOKEN ghcr.io/shivaswaroop40/podling:v1 \
            --user "$GITHUB_REPOSITORY_OWNER" --role "what you do" --fields "things you care about"
        env:
          GITHUB_TOKEN: ${{ github.token }}
      - run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add podling-light.svg podling-dark.svg
          git diff --cached --quiet || (git commit -m "Podling update" && git push)
```

Then show him in your README:

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="podling-dark.svg">
  <img alt="Podling, a small Kubernetes pod with a face" src="podling-light.svg" width="830">
</picture>
```

## How it works

`card.py` is one Python file with no dependencies. It reads your contribution calendar from the GitHub API and writes two SVGs, one light and one dark. The animation is plain CSS inside the SVG, so it plays in a README without scripts.

The image is built for amd64 and arm64, pushed to GHCR and signed with keyless Cosign on every `v*` tag. To check the signature:

```sh
cosign verify ghcr.io/shivaswaroop40/podling:v1 \
  --certificate-identity-regexp '^https://github.com/shivaswaroop40/podling/' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

To try a state locally: `python3 card.py days.json --name "You" --mood scaled`, where `days.json` looks like `{"2026-12-23": 4, ...}`.

MIT licensed.
