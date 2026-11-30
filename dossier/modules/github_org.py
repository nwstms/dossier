"""Public GitHub footprint of an organisation.

Lists the org's public repositories and the languages/metadata GitHub exposes.
Useful for spotting what tech a company builds with and where to look for
accidentally public code. Only reads the public API. An optional token just
raises the rate limit.
"""

from __future__ import annotations

import os

from ..module import Module, ModuleError, Option
from ..net import client


class GithubOrg(Module):
    name = "code/github_org"
    description = "Public repositories of a GitHub organisation"

    options = [
        Option("org", required=True, desc="GitHub org or user name"),
        Option("token", desc="GitHub token to raise the rate limit (optional)"),
        Option("max_repos", default="100", desc="how many repos to pull at most"),
    ]

    def run(self, ctx):
        org = self.get("org").strip().strip("/").split("/")[-1]
        token = self.get("token") or os.environ.get("GITHUB_TOKEN", "")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            limit = max(1, int(self.get("max_repos")))
        except ValueError:
            limit = 100

        repos = []
        page = 1
        while len(repos) < limit:
            r = client().get(f"https://api.github.com/orgs/{org}/repos",
                             params={"per_page": 100, "page": page, "type": "public"},
                             headers=headers)
            if r.status_code == 404:
                # maybe it's a user account, not an org
                r = client().get(f"https://api.github.com/users/{org}/repos",
                                 params={"per_page": 100, "page": page}, headers=headers)
            if r.status_code == 403 and "rate limit" in r.text.lower():
                raise ModuleError("GitHub rate limit hit, set a token")
            if r.status_code == 404:
                raise ModuleError(f"no such org or user: {org}")
            r.raise_for_status()
            batch = r.json()
            if not batch:
                break
            repos.extend(batch)
            page += 1

        repos = repos[:limit]
        ctx.session.add("org", org, source=self.name, github=True, public_repos=len(repos))
        langs: dict[str, int] = {}
        for repo in repos:
            lang = repo.get("language")
            if lang:
                langs[lang] = langs.get(lang, 0) + 1
            ctx.session.add("repo", repo["full_name"], source=self.name, org=org,
                            language=lang, stars=repo.get("stargazers_count", 0),
                            url=repo.get("html_url"),
                            pushed=repo.get("pushed_at", "")[:10],
                            archived=repo.get("archived", False))

        ctx.ok(f"{len(repos)} public repos for {org}")
        if langs:
            top = sorted(langs.items(), key=lambda kv: -kv[1])[:6]
            ctx.line("[muted]languages:[/muted] " + ", ".join(f"{l} ({n})" for l, n in top))
        for repo in sorted(repos, key=lambda r: -r.get("stargazers_count", 0))[:12]:
            star = repo.get("stargazers_count", 0)
            ctx.line(f"[muted]*{star:<5}[/muted] {repo['full_name']}  "
                     f"[muted]{repo.get('language') or ''}[/muted]")
