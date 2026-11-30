"""The interactive console: prompt, command dispatch, module loop."""

from __future__ import annotations

import shlex
from dataclasses import dataclass

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.formatted_text import ANSI
from prompt_toolkit.history import FileHistory
from prompt_toolkit.styles import Style
from rich.panel import Panel
from rich.table import Table

from . import banner
from .context import Session
from .module import Module, ModuleError
from .registry import load_modules
from .ui import THEME, console, err, info, ok, warn


@dataclass
class RunContext:
    """Passed to a module's run(). Thin wrappers so modules don't import ui."""
    session: Session
    module: Module

    def ok(self, m): ok(m)
    def warn(self, m): warn(m)
    def info(self, m): info(m)
    def line(self, m): console.print("    " + m)
    def hint(self, m): console.print(f"    [muted]hint: {m}[/muted]")


class ConsoleCompleter(Completer):
    """Tab completion for commands, module names and option keys."""

    def __init__(self, con: "DossierConsole"):
        self.con = con

    def get_completions(self, document, complete_event):
        text = document.text_before_cursor.lstrip()
        parts = text.split()
        # first word -> command
        if len(parts) <= 1 and not text.endswith(" "):
            word = parts[0] if parts else ""
            for cmd in self.con.commands:
                if cmd.startswith(word):
                    yield Completion(cmd, start_position=-len(word))
            return
        cmd = parts[0]
        word = "" if text.endswith(" ") else parts[-1]
        if cmd == "use":
            for name in self.con.modules:
                if name.startswith(word):
                    yield Completion(name, start_position=-len(word))
        elif cmd in ("set", "unset") and self.con.current:
            for opt in self.con.current.opts:
                if opt.lower().startswith(word.lower()):
                    yield Completion(opt, start_position=-len(word))
        elif cmd in ("export", "report"):
            for sub in ("report", "json"):
                if sub.startswith(word):
                    yield Completion(sub, start_position=-len(word))
        elif cmd == "show":
            for sub in ("entities", "workspace", "options"):
                if sub.startswith(word):
                    yield Completion(sub, start_position=-len(word))


class DossierConsole:
    def __init__(self, workspace: str = "default"):
        self.modules = load_modules()
        self.session = Session(workspace)
        self.current: Module | None = None
        self.commands = {
            "help": self.c_help, "?": self.c_help,
            "use": self.c_use, "back": self.c_back,
            "options": self.c_options, "set": self.c_set, "unset": self.c_unset,
            "run": self.c_run, "exploit": self.c_run,
            "info": self.c_info, "search": self.c_search, "modules": self.c_modules,
            "show": self.c_show, "target": self.c_target,
            "workspace": self.c_workspace, "save": self.c_save,
            "export": self.c_export, "report": self.c_export,
            "banner": lambda a: banner.show(len(self.modules)),
            "clear": lambda a: console.clear(),
            "exit": self.c_exit, "quit": self.c_exit,
        }
        self.pt_style = Style.from_dict({"": "", "prompt": "#00d7d7 bold"})
        # prompt_toolkit writes the history file on every accepted line, so the
        # directory has to exist before the first keypress, not just at save()
        self.session.data_dir.mkdir(parents=True, exist_ok=True)
        self.ptk = PromptSession(
            history=FileHistory(str(self.session.data_dir / ".history")),
            completer=ConsoleCompleter(self), complete_while_typing=True,
            style=self.pt_style,
        )

    # prompt ---------------------------------------------------------------

    def prompt_text(self):
        import io

        from rich.console import Console as RC
        buf = io.StringIO()
        rc = RC(file=buf, theme=THEME, highlight=False,
                force_terminal=True, color_system="standard", width=200)
        ws = self.session.workspace
        label = f"dossier([target]{ws}[/target])"
        if self.current:
            label += f" [accent]{self.current.name}[/accent]"
        rc.print(label + " [prompt]> [/prompt]", end="")
        return ANSI(buf.getvalue())

    # loop -----------------------------------------------------------------

    def run(self):
        banner.show(len(self.modules))
        while True:
            try:
                raw = self.ptk.prompt(self.prompt_text())
            except KeyboardInterrupt:
                continue
            except EOFError:
                break
            if not self.dispatch(raw):
                break
        self.session.save()
        console.print("[muted]session saved, bye[/muted]")

    def dispatch(self, raw: str) -> bool:
        raw = raw.strip()
        if not raw:
            return True
        self.session.history.append(raw)
        try:
            parts = shlex.split(raw)
        except ValueError:
            parts = raw.split()
        cmd, args = parts[0].lower(), parts[1:]
        fn = self.commands.get(cmd)
        if not fn:
            err(f"unknown command: {cmd}  (try 'help')")
            return True
        try:
            result = fn(args)
        except ModuleError as e:
            err(str(e))
            return True
        except Exception as e:
            err(f"{type(e).__name__}: {e}")
            return True
        return result is not False

    # commands -------------------------------------------------------------

    def c_help(self, args):
        t = Table(box=None, padding=(0, 2, 0, 0))
        t.add_column("command", style="accent")
        t.add_column("what it does", style="muted")
        rows = [
            ("use <module>", "select a module"),
            ("search <text>", "find modules"),
            ("modules", "list all modules"),
            ("options", "show the current module's options"),
            ("set <opt> <value>", "set an option"),
            ("run", "run the current module"),
            ("info", "details about the current module"),
            ("back", "leave the current module"),
            ("show entities", "everything collected so far"),
            ("show workspace", "workspace summary"),
            ("target <domain>", "set the engagement target"),
            ("workspace <name>", "switch or create a workspace"),
            ("save", "save the workspace now"),
            ("export report", "write the HTML report + graph"),
            ("export json", "dump all entities as JSON"),
            ("banner / clear", "redraw banner / clear screen"),
            ("exit", "save and quit"),
        ]
        for a, b in rows:
            t.add_row(a, b)
        console.print(t)

    def c_modules(self, args):
        self._print_modules(self.modules.items())

    def c_search(self, args):
        if not args:
            return err("usage: search <text>")
        q = " ".join(args).lower()
        hits = [(n, m) for n, m in self.modules.items()
                if q in n.lower() or q in m.description.lower()]
        if not hits:
            return warn(f"no modules match '{q}'")
        self._print_modules(hits)

    def _print_modules(self, items):
        t = Table(title="modules", title_style="brand", box=None, padding=(0, 2, 0, 0))
        t.add_column("#", style="muted", justify="right")
        t.add_column("name", style="accent")
        t.add_column("type", style="muted")
        t.add_column("description", style="white")
        for i, (name, m) in enumerate(items):
            t.add_row(str(i), name, "active" if m.active else "passive", m.description)
        console.print(t)

    def c_use(self, args):
        if not args:
            return err("usage: use <module>")
        name = args[0]
        cls = self.modules.get(name)
        if not cls:
            matches = [n for n in self.modules if name in n]
            if len(matches) == 1:
                cls = self.modules[matches[0]]
            else:
                return err(f"no such module: {name}")
        self.current = cls()
        # prefill a 'domain' option from the target if there is one
        if self.session.target:
            for key in ("domain", "target"):
                if key in self.current.opts and not self.current.opts[key].value:
                    self.current.opts[key].value = self.session.target
        info(f"using [accent]{self.current.name}[/accent]")
        # show what it needs right away, so it's clear what to do next
        self.c_options([])
        missing = self.current.missing()
        if missing:
            console.print(f"[muted]next: set {' and '.join(missing)}, then[/muted] [accent]run[/accent]")
        else:
            console.print("[muted]next:[/muted] [accent]run[/accent]")

    def c_back(self, args):
        self.current = None

    def _need_module(self) -> bool:
        if not self.current:
            err("no module selected (use <module>)")
            return False
        return True

    def c_options(self, args):
        if not self._need_module():
            return
        t = Table(box=None, padding=(0, 2, 0, 0))
        t.add_column("option", style="accent")
        t.add_column("value", style="count")
        t.add_column("required", justify="center")
        t.add_column("description", style="muted")
        for o in self.current.opts.values():
            req = "[err]yes[/err]" if o.required else "[muted]no[/muted]"
            val = o.current or "[muted]-[/muted]"
            t.add_row(o.name, val, req, o.desc)
        console.print(Panel(t, title=f"[accent]{self.current.name}[/accent]",
                            border_style="muted", title_align="left"))

    def c_set(self, args):
        if not self._need_module():
            return
        if len(args) < 2:
            return err("usage: set <option> <value>")
        key, value = args[0], " ".join(args[1:])
        real = self.current.set(key, value)
        ok(f"{real} = {value}")

    def c_unset(self, args):
        if not self._need_module() or not args:
            return err("usage: unset <option>")
        self.current.set(args[0], "")
        ok(f"{args[0]} cleared")

    def c_run(self, args):
        if not self._need_module():
            return
        missing = self.current.missing()
        if missing:
            err(f"missing required option(s): {', '.join(missing)}")
            self.c_options([])
            return
        if self.current.active:
            warn("this module sends traffic to the target, make sure it's authorized")
        before = len(self.session.entities)
        ctx = RunContext(session=self.session, module=self.current)
        self.current.run(ctx)
        gained = len(self.session.entities) - before
        info(f"done, {gained} new entities (total {len(self.session.entities)})")
        self.session.save()

    def c_info(self, args):
        if not self._need_module():
            return
        m = self.current
        body = f"[brand]{m.name}[/brand]\n[muted]{m.description}[/muted]\n\n"
        body += f"author: {m.author}\ntype:   {'active' if m.active else 'passive (public sources)'}"
        console.print(Panel(body, border_style="muted"))
        self.c_options([])

    def c_show(self, args):
        what = args[0] if args else "entities"
        if what in ("entity", "entities", "ent"):
            self._show_entities(args[1:])
        elif what in ("workspace", "ws"):
            self._show_workspace()
        elif what in ("options", "opts"):
            self.c_options([])
        else:
            err("show what? (entities | workspace | options)")

    def _show_entities(self, args):
        filt = args[0] if args else None
        ents = sorted(self.session.entities.values(), key=lambda e: (e.type, e.value))
        if filt:
            ents = [e for e in ents if e.type == filt]
        if not ents:
            return warn("nothing collected yet")
        t = Table(box=None, padding=(0, 2, 0, 0))
        t.add_column("type", style="accent")
        t.add_column("value", style="white")
        t.add_column("source", style="muted")
        for e in ents:
            t.add_row(e.type, e.value, e.source)
        console.print(t)
        console.print(f"[muted]{len(ents)} entities[/muted]")

    def _show_workspace(self):
        s = self.session
        counts = s.counts()
        t = Table(box=None, padding=(0, 2, 0, 0))
        t.add_column("entity", style="accent")
        t.add_column("count", style="count", justify="right")
        for k in sorted(counts):
            t.add_row(k, str(counts[k]))
        title = f"workspace [target]{s.workspace}[/target]"
        if s.target:
            title += f"  [muted]|[/muted]  target [target]{s.target}[/target]"
        console.print(Panel(t if counts else "[muted]empty[/muted]",
                            title=title, title_align="left", border_style="muted"))

    def c_target(self, args):
        if not args:
            return info(f"target: {self.session.target or '[muted]none[/muted]'}")
        self.session.target = args[0]
        self.session.add("domain", args[0], source="target")
        ok(f"target = {args[0]}")

    def c_workspace(self, args):
        if not args:
            return info(f"workspace: {self.session.workspace}")
        self.session.save()
        self.session = Session(args[0], self.session.data_dir)
        ok(f"workspace = {args[0]}")

    def c_save(self, args):
        self.session.save()
        ok(f"saved to {self.session.path}")

    def c_export(self, args):
        from . import report
        kind = args[0] if args else "report"
        out_dir = self.session.data_dir / self.session.workspace
        if kind in ("report", "html", "graph"):
            path = report.write_report(self.session, out_dir / "report.html")
            ok(f"report written to {path}")
            info("open it in a browser for the graph")
        elif kind == "json":
            path = report.write_json(self.session, out_dir / "entities.json")
            ok(f"json written to {path}")
        else:
            err("export what? (report | json)")

    def c_exit(self, args):
        return False
