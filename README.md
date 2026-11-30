# dossier

Interactive OSINT console for authorized recon.

It works like msfconsole: you start it, pick a module, set its options and run it. Everything a module finds goes into a shared workspace, so modules build on each other, and at the end you export one HTML file with a graph of how it all connects.

Every module here uses only public sources (certificate transparency, RDAP, public DNS, the GitHub API, breach-exposure lookups). Nothing talks to the target's own systems. Use it only on organisations you're authorized to assess.

```
dossier(acme) > use infra/subdomains
[*] using infra/subdomains
dossier(acme) > set domain example.com
[+] domain = example.com
dossier(acme) > run
[+] 42 subdomains for example.com
dossier(acme) > export report
[+] report written to workspaces/acme/report.html
```

## Install

Python 3.10+.

Linux / macOS:

```
git clone https://github.com/<user>/dossier
cd dossier
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Windows (PowerShell):

```
git clone https://github.com/<user>/dossier
cd dossier
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
```

Then run it:

```
dossier
```

## How it works

Three pieces:

- **Modules** do one thing each (find subdomains, check mail security, list a GitHub org's repos...). You select one with `use`, configure it with `set`, run it with `run`.
- **Workspace** is the shared store. Results are "entities": domain, subdomain, host, ip, email, person, org, repo, leak, and so on. Every module reads what others found and adds its own. The workspace is saved to disk, so you can close the console and come back to it.
- **Report** turns the workspace into a single HTML file: an interactive graph plus searchable tables. It loads nothing from the internet.

## Commands

```
help                    list commands
modules                 list every module
search <text>           find modules by name or description
use <module>            select a module
options                 show the current module's options
set <option> <value>    set an option
unset <option>          clear it
run                     run the current module
info                    details about the current module
back                    deselect the module
show entities [type]    everything collected (optionally one type)
show workspace          counts per entity type
target <domain>         set the engagement target (prefills module options)
workspace <name>        switch or create a workspace
export report           write workspaces/<name>/report.html
export json             dump all entities as JSON
save                    save now
exit                    save and quit
```

Tab completes commands, module names and option keys. Up/down walks history.

## Modules

| Module | What it does |
|---|---|
| infra/subdomains | subdomains from Certificate Transparency (crt.sh) |
| infra/dns_records | A / AAAA / MX / NS / TXT records |
| infra/rdap | domain registration data (RDAP, the modern WHOIS) |
| infra/ip_asn | owner and ASN of an IP |
| infra/mail_security | SPF / DMARC / DKIM posture, i.e. how spoofable the domain's mail is |
| code/github_org | public repos of a GitHub org or user, with languages |
| people/email_format | build likely email addresses from names + domain |
| people/breach_check | which breaches an email appears in |

Modules are marked `passive` or `active`. Everything here is passive (public sources). If you add a module that touches the target directly, mark it `active` and the console warns before running it.

### Breach checking

`people/breach_check` uses Have I Been Pwned. It reports which breaches an address appears in, when, and what kind of data each exposed. It does not retrieve passwords: HIBP doesn't serve them, and this tool doesn't try to. The point is exposure, so you can advise people to rotate credentials and turn on 2FA, not account access.

It needs an API key (`set api_key ...` or the `HIBP_API_KEY` env var). Keys are at https://haveibeenpwned.com/API/Key.

### API keys and rate limits

- `code/github_org` works without a token but hits a low rate limit. Set `token` or `GITHUB_TOKEN` for more.
- `people/breach_check` needs a HIBP key as above.

Nothing else needs a key.

## Report

`export report` writes `workspaces/<name>/report.html`. Open it in a browser:

- a force-directed graph of every entity and the links between them (drag nodes, scroll to zoom, click a legend item to hide a type)
- searchable tables grouped by entity type

`export json` writes the same data as JSON for use elsewhere.

## Adding a module

A module is one file in `dossier/modules/` with a `Module` subclass:

```python
from ..module import Module, Option

class MyModule(Module):
    name = "category/thing"
    description = "what it does"
    options = [Option("domain", required=True, desc="...")]

    def run(self, ctx):
        value = self.get("domain")
        # ... do the lookup ...
        ctx.session.add("subdomain", "api.example.com", source=self.name)
        ctx.ok("done")
```

It's picked up automatically. Use `ctx.session.add(type, value, source=..., **attrs)` to store results; attributes named `person`, `email`, `root`, `domain` or `org` are used as graph links.

## Tests

```
pip install -e ".[dev]"
pytest
```

## License

MIT
