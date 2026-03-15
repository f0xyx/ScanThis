from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.syntax import Syntax
from rich import box
from rich.tree import Tree
from rich import print as rprint
import os
import json

class CLIFormatter:
    def __init__(self):
        self.console = Console()

    def to_json(self, data):
        return json.dumps(data, indent=2)

    def to_markdown(self, title, symbols):
        md = f"# {title}\n\n"
        md += "| Name | Type | File | Line |\n"
        md += "| --- | --- | --- | --- |\n"
        for s in symbols:
            f = s['file'].replace('\\', '/')
            md += f"| {s['name']} | {s['type']} | {f} | {s['line']} |\n"
        return md

    def find_results(self, keyword, results):
        self.console.print(Panel(f"[bold cyan]SEARCH RESULTS: {keyword}[/bold cyan]", expand=False))
        
        if not results['exact'] and not results['related']:
            self.console.print("[yellow]No matches found.[/yellow]")
            return

        if results['exact']:
            table = Table(title="Exact Matches", box=None)
            table.add_column("Symbol", style="magenta")
            table.add_column("Type", style="green")
            table.add_column("Location", style="blue")
            for s in results['exact']:
                table.add_row(s['name'], s['type'], f"{s['file']}:{s['line']}")
            self.console.print(table)

        if results['related']:
            table = Table(title="Related Symbols", box=None)
            table.add_column("Symbol", style="magenta")
            table.add_column("Location", style="blue")
            for s in results['related']:
                table.add_row(s['name'], f"{s['file']}:{s['line']}")
            self.console.print(table)

    def list_symbols(self, symbols, title="SYMBOLS"):
        self.console.print(Panel(f"[bold cyan]{title}[/bold cyan]", expand=False))
        if not symbols:
            self.console.print("[yellow]No symbols found.[/yellow]")
            return

        table = Table(box=None)
        table.add_column("Symbol", style="magenta")
        table.add_column("Type", style="green")
        table.add_column("Location", style="blue")
        
        for s in sorted(symbols, key=lambda x: (x['file'], x['line'])):
            f = s['file'].replace('\\', '/')
            table.add_row(s['name'], s['type'], f"{f}:{s['line']}")
        
        self.console.print(table)

    def usage_results(self, symbol, usages):
        self.console.print(Panel(f"[bold cyan]USAGES: {symbol}[/bold cyan]", expand=False))
        if not usages:
            self.console.print("[yellow]No direct usages found.[/yellow]")
            return

        table = Table(box=None)
        table.add_column("Caller", style="magenta")
        table.add_column("Location", style="blue")
        for u in usages:
            f = u['file'].replace('\\', '/')
            table.add_row(u['caller'], f"{f}:{u['line']}")
        self.console.print(table)

    def risk_results(self, ranked, explain=True, show_rules=False, show_lowering=True, group_by_cat=False):
        self.console.print(Panel(f"[bold red]RISK AUDIT REPORT[/bold red]", border_style="red", expand=False))
        
        if not ranked:
            self.console.print("[yellow]No risks detected in current scan range.[/yellow]")
            return

        # Grouping logic
        if group_by_cat:
            from collections import defaultdict
            groups = defaultdict(list)
            for item in ranked:
                cat = item['categories'][0] if item['categories'] else "general"
                groups[cat].append(item)
            
            for cat, items in groups.items():
                self.console.print(f"\n[bold underline cyan]CATEGORY: {cat.upper()}[/bold underline cyan]")
                for item in items:
                    self._render_risk_item(item, explain, show_rules, show_lowering)
        else:
            for item in ranked:
                self._render_risk_item(item, explain, show_rules, show_lowering)

    def _render_risk_item(self, item, explain, show_rules, show_lowering):
        s = item['symbol']
        f = s['file'].replace('\\', '/')
        
        color = "red" if item['score'] > 50 else "yellow"
        score_text = Text(f" {item['score']} ", style=f"bold white on {color}")
        
        self.console.print(f"\n[bold]{s['name']}[/bold]   {score_text}  [dim]Confidence: {item['confidence']}  {f}:{s['line']}[/dim]")
        
        if explain:
            self.console.print(f"  [magenta]Categories:[/magenta] {', '.join(item['categories'])}")
            self.console.print("  [cyan]Evidence:[/cyan]")
            for ev in item['evidence']:
                self.console.print(f"    - {ev}")
            
            if item.get('why_matters'):
                self.console.print(f"  [yellow]Why this matters:[/yellow]\n    - {item['why_matters']}")

            if item.get('why_higher'):
                self.console.print("  [bold red]Why ranked higher:[/bold red]")
                for factor in item['why_higher']:
                    self.console.print(f"    - {factor}")

            if show_lowering and item.get('why_lower'):
                self.console.print("  [bold green]Why ranked lower:[/bold green]")
                for factor in item['why_lower']:
                    self.console.print(f"    - {factor}")

        if show_rules and item['matched_rules']:
            self.console.print(f"  [dim]Rules: {', '.join(item['matched_rules'])}[/dim]")

    def hotspots_results(self, ranked, show_signals=True):
        self.console.print(Panel("[bold cyan]HOTSPOT ANALYSIS[/bold cyan]", expand=False))
        
        table = Table(box=None, padding=(0, 1, 1, 1))
        table.add_column("Symbol", style="magenta", width=25)
        table.add_column("Score", style="yellow", justify="right")
        table.add_column("Confidence", style="dim")
        table.add_column("Location", style="blue")

        for item in ranked:
            s = item['symbol']
            f = s['file'].replace('\\', '/')
            table.add_row(s['name'], str(item['score']), item['confidence'], f"{f}:{s['line']}")
            
            if show_signals:
                signals_str = ", ".join(item['signals']) if item['signals'] else "standard connectivity"
                table.add_row(Text(f"  signals: {signals_str}", style="dim"), "", "", "")
                table.add_row(Text(f"  why: {item['why']}", style="dim italic"), "", "", "")
                
                if item.get('why_not_higher'):
                    reasons = [r for r in item['why_not_higher'] if r]
                    if reasons:
                        table.add_row(Text(f"  why not higher: {', '.join(reasons)}", style="dim cyan"), "", "", "")
            table.add_row("", "", "", "") # Spacer

        self.console.print(table)

    def explain_results(self, symbol, data):
        self.console.print(Panel(f"[bold green]INTELLIGENCE REPORT: {symbol}[/bold green]", expand=False))
        
        if data['risk']:
            self.risk_results([data['risk']], explain=True)
        else:
            self.console.print("\n[dim]RISK: Low/No sensitive signals matched.[/dim]")

        if data['hotspot']:
            self.hotspots_results([data['hotspot']], show_signals=True)
        else:
            self.console.print("\n[dim]HOTSPOT: Low priority.[/dim]")

        self.console.print("\n[bold cyan]SYMBOLS & USAGES[/bold cyan]")
        res = data['summary']
        if res['exact']:
            s = res['exact'][0]
            self.console.print(f"  [magenta]Role:[/magenta] {s.get('role_hint', 'general')}")
            self.console.print(f"  [magenta]Complexity:[/magenta] {s.get('complexity', 1)}")
        
        self.console.print(f"  [magenta]Usages:[/magenta] {len(data['usages'])} direct callers")
        
        if data['usages']:
            tree = Tree("[dim]Call Sites[/dim]")
            for u in data['usages'][:10]:
                tree.add(f"[blue]{u['file']}:{u['line']}[/blue] [dim]({u['caller']})[/dim]")
            self.console.print(tree)

        if data.get('full'):
            if data.get('impact'):
                self.console.print("\n[bold red]TRANSITIVE IMPACT (BLAST RADIUS)[/bold red]")
                table = Table(box=None)
                table.add_column("Caller", style="magenta")
                table.add_column("Location", style="blue")
                visited = set()
                for c in data['impact'][:10]: # Limit for clarity
                    if c['caller'] not in visited:
                        table.add_row(c['caller'], f"{c['file'].replace('\\', '/')}:{c['line']}")
                        visited.add(c['caller'])
                self.console.print(table)
            
            if data.get('trace'):
                self.console.print("\n[bold orange]CALL GRAPH TRACE[/bold orange]")
                # We could render the graph more nicely here or just show children
                self.console.print(f"[dim]Symbol structure and dependencies detected. Root: {data['trace']['name']}[/dim]")

    def impact_results(self, symbol, callers):
        self.console.print(Panel(f"[bold red]IMPACT ANALYSIS: {symbol}[/bold red]", border_style="red", expand=False))
        self.console.print(f"Transitive blast radius ([bold]{len(callers)}[/bold] direct/indirect callers)\n")
        
        if not callers:
            self.console.print("[dim]No callers found. Change risk is isolated.[/dim]")
            return

        table = Table(box=None)
        table.add_column("Caller", style="magenta")
        table.add_column("Location", style="blue")
        
        visited = set()
        for c in callers:
            if c['caller'] not in visited:
                table.add_row(c['caller'], f"{c['file'].replace('\\', '/')}:{c['line']}")
                visited.add(c['caller'])
        self.console.print(table)

    def dead_code_results(self, dead):
        self.console.print(Panel("[bold red]DEAD CODE CANDIDATES[/bold red]", expand=False))
        if not dead:
            self.console.print("[green]No dead code detected.[/green]")
            return
        
        table = Table(box=None)
        table.add_column("Symbol", style="magenta")
        table.add_column("Location", style="blue")
        for s in dead:
            f = s['file'].replace('\\', '/')
            table.add_row(s['name'], f"{f}:{s['line']}")
        self.console.print(table)

    def stats_results(self, stats):
        self.console.print(Panel("[bold cyan]SCANTHIS STATISTICS[/bold cyan]", expand=False))
        
        table = Table(box=None)
        table.add_column("Metric", style="magenta")
        table.add_column("Value", style="green", justify="right")
        
        table.add_row("Files Scanned", str(stats.get('total_files', 0)))
        table.add_row("Total Symbols", str(stats.get('total_symbols', 0)))
        table.add_row("Functions", str(stats.get('total_functions', 0)))
        table.add_row("Classes", str(stats.get('total_classes', 0)))
        table.add_row("Average Complexity", f"{stats.get('avg_complexity', 0):.2f}")
        table.add_row("High-Risk Areas", str(len(stats.get('risk_summary', []))))
        table.add_row("Critical Hotspots", str(len(stats.get('hotspots', []))))
        table.add_row("Dead Code Count", str(stats.get('dead_code_count', 0)))
        
        self.console.print(table)
        
        if stats.get('top_files_by_func'):
            self.console.print("\n[bold]Density: Top Files by Functions[/bold]")
            for file, count in stats['top_files_by_func']:
                self.console.print(f"  [blue]{file.replace('\\', '/')}[/blue]: [green]{count}[/green]")
        print()

    def rename_preview(self, symbol, results):
        self.console.print(Panel(f"[bold yellow]RENAME PREVIEW: {symbol}[/bold yellow]", expand=False))
        self.console.print(f"Found [bold]{len(results['definitions'])}[/bold] definitions and [bold]{len(results['usages'])}[/bold] call sites.\n")

        table = Table(box=None)
        table.add_column("Site", style="magenta")
        table.add_column("Location", style="blue")
        
        all_sites = results['definitions'] + results['usages']
        for site in sorted(all_sites, key=lambda x: (x['file'], x['line'])):
            name = site.get('name', site.get('callee'))
            table.add_row(name, f"{site['file'].replace('\\', '/')}:{site['line']}")
        self.console.print(table)

    def orphan_results(self, orphans, title="ORPHAN ROUTES"):
        self.console.print(Panel(f"[bold red]{title}[/bold red]", expand=False))
        if not orphans:
            self.console.print("[green]No orphans detected.[/green]")
            return
        
        table = Table(box=None)
        table.add_column("Orphan", style="magenta")
        table.add_column("Location", style="blue")
        for r in orphans:
            table.add_row(r['name'], f"{r['file'].replace('\\', '/')}:{r['line']}")
        self.console.print(table)

    def entrypoint_results(self, entrypoints):
        self.console.print(Panel("[bold cyan]PUBLIC ENTRYPOINTS & STARTUP LOGIC[/bold cyan]", expand=False))
        if not entrypoints:
            self.console.print("[yellow]No obvious entrypoints detected.[/yellow]")
            return

        table = Table(box=None)
        table.add_column("Entrypoint", style="magenta")
        table.add_column("Role", style="green")
        table.add_column("Location", style="blue")
        
        for e in entrypoints:
            f = e['file'].replace('\\', '/')
            table.add_row(e['name'], e.get('role_hint', 'entrypoint'), f"{f}:{e['line']}")
        self.console.print(table)

    def complexity_results(self, report):
        self.console.print(Panel("[bold cyan]COMPLEXITY & DENSITY REPORT[/bold cyan]", expand=False))
        
        # Distribution
        dist = report['distribution']
        dist_str = f"[green]Low: {dist['low']}[/green] | [yellow]Med: {dist['medium']}[/yellow] | [red]High: {dist['high']}[/red] | [bold red]Critical: {dist['critical']}[/bold red]"
        self.console.print(f"  Distribution: {dist_str}")
        self.console.print(f"  Average Complexity: [bold]{report['avg']:.2f}[/bold]\n")

        table = Table(title="Top 10 Complex Areas", box=None)
        table.add_column("Symbol", style="magenta")
        table.add_column("Cx", style="bold red", justify="right")
        table.add_column("Location", style="blue")
        
        for s in report['top'][:10]:
            f = s['file'].replace('\\', '/')
            table.add_row(s['name'], str(s.get('complexity', 1)), f"{f}:{s['line']}")
        self.console.print(table)

    def api_results(self, apis):
        self.console.print(Panel("[bold cyan]INTERNAL API & REQUEST BOUNDARIES[/bold cyan]", expand=False))
        if not apis:
            self.console.print("[yellow]No API/Request handlers detected.[/yellow]")
            return

        table = Table(box=None)
        table.add_column("API Symbol", style="magenta")
        table.add_column("Type", style="green")
        table.add_column("Location", style="blue")
        for a in apis:
            f = a['file'].replace('\\', '/')
            table.add_row(a['name'], a['type'], f"{f}:{a['line']}")
        self.console.print(table)

    def diff_results(self, diff_data):
        self.console.print(Panel("[bold cyan]STRUCTURAL DIFF ANALYSIS[/bold cyan]", expand=False))
        
        has_changes = False
        
        if diff_data['added']:
            has_changes = True
            self.console.print("\n[bold green]+ ADDED SYMBOLS[/bold green]")
            table = Table(box=None)
            table.add_column("Symbol", style="magenta")
            table.add_column("Location", style="blue")
            for s in diff_data['added']:
                table.add_row(s['name'], f"{s['file']}:{s['line']}")
            self.console.print(table)
            
        if diff_data['deleted']:
            has_changes = True
            self.console.print("\n[bold red]- DELETED SYMBOLS[/bold red]")
            table = Table(box=None)
            table.add_column("Symbol", style="magenta")
            table.add_column("Location", style="blue")
            for s in diff_data['deleted']:
                table.add_row(s['name'], f"{s['file']}:{s['line']}")
            self.console.print(table)
            
        if diff_data['modified']:
            has_changes = True
            self.console.print("\n[bold yellow]~ MODIFIED SYMBOLS[/bold yellow]")
            for m in diff_data['modified']:
                s = m['symbol']
                self.console.print(f"  [magenta]{s['name']}[/magenta] [dim]({s['file']}:{s['line']})[/dim]")
                for change in m['changes']:
                    self.console.print(f"    [dim]• {change}[/dim]")
                
                if 'text_diff' in m:
                    self.console.print("    [dim]Code Changes:[/dim]")
                    for line in m['text_diff'].splitlines():
                        style = ""
                        if line.startswith('+'): style = "green"
                        elif line.startswith('-'): style = "red"
                        elif line.startswith('@@'): style = "cyan"
                        
                        if style:
                            self.console.print(f"      [{style}]{line}[/{style}]")
                        else:
                            self.console.print(f"      {line}")
                    
        if not has_changes:
            self.console.print("[green]No structural changes detected relative to saved index.[/green]")

    def guard_map(self, data):
        self.console.print(Panel("[bold cyan]GUARD MAP[/bold cyan]", expand=False))
        table = Table(box=box.ROUNDED)
        table.add_column("Guard", style="magenta")
        table.add_column("Type", style="dim")
        table.add_column("Protects", style="green")
        
        for g in data:
            targets = "\n".join([f"* {t['name']} ({t['file']}:{t['line']})" for t in g['protects'][:5]])
            if len(g['protects']) > 5: targets += f"\n... and {len(g['protects'])-5} more"
            table.add_row(g['name'], g['type'], targets)
        self.console.print(table)

    def mutation_map(self, data):
        self.console.print(Panel("[bold yellow]MUTATION MAP[/bold yellow]", expand=False))
        table = Table(box=box.ROUNDED)
        table.add_column("Domain", style="bold blue")
        table.add_column("Symbol", style="magenta")
        table.add_column("Mutation Type", style="yellow")
        
        # Sort by domain
        for m in sorted(data, key=lambda x: x['entity']):
            table.add_row(m['entity'], m['symbol'], m['type'])
        self.console.print(table)

    def schema_usage(self, data):
        self.console.print(Panel("[bold blue]SCHEMA USAGE[/bold blue]", expand=False))
        table = Table(box=box.ROUNDED)
        table.add_column("Field", style="magenta")
        table.add_column("Domain", style="dim")
        table.add_column("Usage (R/W/C)", style="cyan")
        
        for field, stats in sorted(data.items()):
            counts = f"{len(stats['reads'])} / {len(stats['writes'])} / {len(stats['creates'])}"
            table.add_row(field, stats['likely_domain'], counts)
        self.console.print(table)

    def unused_fields(self, data):
        self.console.print(Panel("[bold red]LIKELY UNUSED FIELDS[/bold red]", expand=False))
        table = Table(box=box.ROUNDED)
        table.add_column("Field", style="magenta")
        table.add_column("Domain", style="dim")
        table.add_column("Confidence", style="bold red")
        
        for u in data:
            table.add_row(u['field'], u['domain'], u['confidence'])
        self.console.print(table)

    def dup_logic(self, data):
        self.console.print(Panel("[bold magenta]DUPLICATE LOGIC CANDIDATES[/bold magenta]", expand=False))
        for group in data:
            self.console.print(f"\n[bold]Group: {group['reason']}[/bold]")
            for s in group['symbols']:
                self.console.print(f"  * [magenta]{s['name']}[/magenta] [dim]({s['file']}:{s['line']})[/dim]")

    def state_flow(self, data):
        self.console.print(Panel("[bold green]STATE FLOW INFERENCE[/bold green]", expand=False))
        table = Table(box=box.ROUNDED)
        table.add_column("Entity", style="bold blue")
        table.add_column("Field", style="magenta")
        table.add_column("Updated Via", style="green")
        
        for s in data:
            table.add_row(s['domain'], s['field'], s['via'])
        self.console.print(table)

    def contracts(self, data):
        self.console.print(Panel("[bold white]CONTRACT MAPPING[/bold white]", expand=False))
        for c in data:
            self.console.print(f"\n[cyan]{c['route']}[/cyan]")
            self.console.print(f"  Backend expects: [dim]{', '.join(c['backend_expects']) or 'none'}[/dim]")
            self.console.print(f"  Frontend sends:  [dim]{c['frontend_sends']}[/dim]")
            status_color = "green" if c['status'] == 'matched' else "yellow"
            self.console.print(f"  Status: [{status_color}]{c['status']}[/{status_color}]")

    def aggregate_report(self, data):
        self.console.print(Panel("[bold white]PROJECT COMMAND AUDIT REPORT[/bold white]", style="blue", expand=True))
        
        # Combined small tables or summaries
        self.console.print("\n[bold]1. KEY PROTECTION BOUNDARIES[/bold]")
        for g in data['guards'][:3]:
            self.console.print(f"  * [cyan]{g['name']}[/cyan] protects {len(g['protects'])} paths")
            
        self.console.print("\n[bold]2. TOP DATA MUTATIONS[/bold]")
        for m in data['mutations_summary'][:3]:
            self.console.print(f"  * [{m['entity']}] [magenta]{m['symbol']}[/magenta] ({m['type']})")
            
        self.console.print("\n[bold]3. STATE TRANSITIONS[/bold]")
        for s in data['state_flow'][:3]:
            self.console.print(f"  * {s['domain']} status changed via [magenta]{s['via']}[/magenta]")

        self.console.print("\n[bold cyan]Run specific commands for more detail (e.g. scanthis guard-map)[/bold cyan]")
    def guard_coverage_results(self, data):
        self.console.print(Panel("[bold cyan]GUARD COVERAGE ANALYSIS[/bold cyan]", expand=False))
        
        # Summary
        total = len(data)
        protected = len([d for d in data if d['strength'] == 'clear guard'])
        weak = len([d for d in data if d['strength'] == 'weak evidence'])
        unprotected = len([d for d in data if d['strength'] == 'no clear protection found'])
        
        self.console.print(f"Total Routes: {total}")
        self.console.print(f"Clearly Protected: [green]{protected}[/green]")
        self.console.print(f"Weak Evidence: [yellow]{weak}[/yellow]")
        self.console.print(f"No Clear Protection: [red]{unprotected}[/red]\n")

        table = Table(box=box.MINIMAL_DOUBLE_HEAD)
        table.add_column("Route", style="magenta")
        table.add_column("Strength", style="bold")
        table.add_column("Guards", style="dim")
        table.add_column("Priority", style="dim")
        
        for d in data:
            s_color = "green" if d['strength'] == "clear guard" else "yellow" if d['strength'] == "weak evidence" else "red"
            p_color = "red" if d['priority'] == "elevated" else "dim"
            table.add_row(
                d['route'], 
                f"[{s_color}]{d['strength']}[/{s_color}]", 
                ", ".join(d['guards']) or "none",
                f"[{p_color}]{d['priority']}[/{p_color}]"
            )
        self.console.print(table)

    def route_health_results(self, data):
        self.console.print(Panel("[bold white]ROUTE HEALTH PROFILE[/bold white]", expand=False))
        
        for item in data:
            status_color = "green" if item['status'] == "healthy" else "yellow" if item['status'] == "watch" else "red"
            self.console.print(f"\n[bold]{item['route']}[/bold]  [[{status_color}]{item['status'].upper()}[/{status_color}]]")
            self.console.print(f"  [dim]Location: {item['location']}[/dim]")
            self.console.print(f"  Protection: {item['protection']}")
            self.console.print(f"  Mutation: {item['mutation']}")
            self.console.print(f"  Risk Score: {item['risk_score']}")
            if item['notes']:
                self.console.print("  [yellow]Notes:[/yellow]")
                for n in item['notes']:
                    self.console.print(f"    - {n}")

    def cleanup_plan_results(self, data):
        self.console.print(Panel("[bold green]CLEANUP & REFACTOR PLAN[/bold green]", expand=False))
        
        if data['safe']:
            self.console.print("\n[bold green]1. SAFE CLEANUP CANDIDATES[/bold green]")
            for s in data['safe']:
                self.console.print(f"  * [magenta]{s['item']}[/magenta] ({s['reason']}) [dim]{s.get('file', '')}[/dim]")
                
        if data['consolidate']:
            self.console.print("\n[bold yellow]2. DUPLICATE CONSOLIDATION[/bold yellow]")
            for c in data['consolidate']:
                self.console.print(f"  * [magenta]{c['family']}[/magenta] ({c['copies']} copies)")
                for loc in c['locations']:
                    self.console.print(f"    [dim]-> {loc}[/dim]")
                    
        if data['manual']:
            self.console.print("\n[bold cyan]3. MANUAL REVIEW REQUIRED[/bold cyan]")
            for m in data['manual']:
                self.console.print(f"  * [magenta]{m['item']}[/magenta] ({m['reason']}) [dim]{m['file']}[/dim]")

    def snapshot_list_results(self, data):
        self.console.print(Panel("[bold cyan]AVAILABLE SNAPSHOTS[/bold cyan]", expand=False))
        table = Table(box=box.SIMPLE)
        table.add_column("Name", style="magenta")
        table.add_column("Created", style="blue")
        table.add_column("Routes", style="green")
        
        for s in data:
            table.add_row(s['name'], s['timestamp'], str(s['routes_count']))
        self.console.print(table)

    def tuning_list_results(self, data):
        self.console.print(Panel("[bold cyan]CURRENT TUNING RULES[/bold cyan]", expand=False))
        
        if data['pinned']:
            self.console.print("\n[bold green]PINNED SYMBOLS[/bold green]")
            for p in data['pinned']:
                self.console.print(f"  * {p}")
                
        if data['demoted']:
            self.console.print("\n[bold yellow]DEMOTED SYMBOLS[/bold yellow]")
            for d in data['demoted']:
                self.console.print(f"  * {d}")
                
        if data['ignored']:
            self.console.print("\n[bold red]IGNORED SYMBOLS[/bold red]")
            for i in data['ignored']:
                self.console.print(f"  * {i}")
                
        if data['notes']:
            self.console.print("\n[bold cyan]MANUAL NOTES[/bold cyan]")
            for s, n in data['notes'].items():
                self.console.print(f"  * [bold]{s}[/bold]: {n}")
