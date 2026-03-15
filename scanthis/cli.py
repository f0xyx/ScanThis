import sys
import argparse
import os
from scanthis.query import QueryAPI
from scanthis.indexer import Indexer
from scanthis.scanner import CodeScanner
from scanthis.formatter import CLIFormatter
from scanthis.bootstrap import bootstrap, doctor as run_doctor
from scanthis.graph import GraphVisualizer
from rich import print as rprint
from rich.panel import Panel

def get_repo(path=".", force_scan=False, allow_auto_scan=True):
    scanner = CodeScanner()
    cache_paths = scanner.get_cache_paths()
    index_path = cache_paths['index']
    
    indexer = Indexer()
    
    should_scan = force_scan or (allow_auto_scan and (not os.path.exists(index_path) or scanner.is_stale(path)))
    
    if should_scan:
        if not force_scan and os.path.exists(index_path):
            print(f"Index stale, re-scanning {os.path.abspath(path)}...")
        elif not os.path.exists(index_path):
            print(f"No index found, scanning {os.path.abspath(path)}...")
        
        # Perform scan
        files = scanner.scan(path)
        for file_path, lang in files:
            indexer.index_file(file_path, lang)
        
        # Save cache
        if not os.path.exists(scanner.cache_dir):
            os.makedirs(scanner.cache_dir)
        indexer.save_to_json(index_path)
        scanner.save_meta(path)
    else:
        indexer.load_from_json(index_path)
        
    return indexer

def main():
    # Step 0: Auto-bootstrap & Migration check
    bootstrap()
    
    # Base parser for global arguments
    base_parser = argparse.ArgumentParser(add_help=False)
    base_parser.add_argument("--json", action="store_true", help="Output in JSON format")
    base_parser.add_argument("--md", action="store_true", help="Output in Markdown format")
    base_parser.add_argument("--brief", action="store_true", help="Output in brief format")

    parser = argparse.ArgumentParser(description="ScanThis: Static analysis codebase mapper", parents=[base_parser])
    subparsers = parser.add_subparsers(dest="command")
    
    path = "."

    # Scan command
    scan_parser = subparsers.add_parser("scan", help="Scan a directory (default: current)", parents=[base_parser])
    scan_parser.add_argument("path", help="Directory to scan", nargs="?", default=".")

    # Find command
    find_parser = subparsers.add_parser("find", help="Find symbol/function/class/file", parents=[base_parser])
    find_parser.add_argument("keyword", help="Keyword to search")

    # List command
    list_parser = subparsers.add_parser("list", help="List symbols", parents=[base_parser])
    list_parser.add_argument("type", choices=["func", "class", "route", "event", "api"], help="Type of symbols to list")

    # Advanced Analysis
    subparsers.add_parser("entrypoints", help="Identify public surface areas and startup logic", parents=[base_parser])
    subparsers.add_parser("complexity", help="Show structural density and technical debt report", parents=[base_parser])

    # Usage command
    usage_parser = subparsers.add_parser("usage", help="Find usage of a symbol", parents=[base_parser])
    usage_parser.add_argument("symbol", help="Symbol name")

    # Inspect command
    inspect_parser = subparsers.add_parser("inspect", help="Detailed view of a symbol", parents=[base_parser])
    inspect_parser.add_argument("symbol", help="Symbol name")

    # Trace command
    trace_parser = subparsers.add_parser("trace", help="Trace call flow of a symbol", parents=[base_parser])
    trace_parser.add_argument("symbol", help="Symbol name")

    # Graph command
    graph_parser = subparsers.add_parser("graph", help="Show call graph for a symbol", parents=[base_parser])
    graph_parser.add_argument("symbol", help="Symbol name")

    # Dead code command
    dead_code_parser = subparsers.add_parser("dead-code", help="Detect dead code", parents=[base_parser])

    # Stats command
    stats_parser = subparsers.add_parser("stats", help="Show codebase statistics", parents=[base_parser])

    # Risk command
    risk_parser = subparsers.add_parser("risk", help="Identify high-risk security/auth areas", parents=[base_parser])
    risk_parser.add_argument("--explain", action="store_true", help="Show detailed risk explanations")
    risk_parser.add_argument("--show-rules", action="store_true", help="Show matched analysis rules")
    risk_parser.add_argument("--show-lowering-factors", action="store_true", help="Show why risk was down-ranked")
    risk_parser.add_argument("--group-by-category", action="store_true", help="Group results by risk category")
    risk_parser.add_argument("--type", help="Filter by symbol type (route, function, etc.)")

    # Hotspots command
    hotspots_parser = subparsers.add_parser("hotspots", help="Identify codebase hotspots", parents=[base_parser])
    hotspots_parser.add_argument("--show-signals", action="store_true", help="Show scoring signals")
    hotspots_parser.add_argument("--exclude-trivial", action="store_true", help="Hide trivial helpers/formatters")
    hotspots_parser.add_argument("--type", help="Filter by symbol type (route, function, etc.)")

    # Explain command
    explain_parser = subparsers.add_parser("explain", help="Show detailed intelligence for a symbol", parents=[base_parser])
    explain_parser.add_argument("symbol", help="Symbol name")
    explain_parser.add_argument("--full", action="store_true", help="Show full transitive impact and related symbols")

    # Impact command
    impact_parser = subparsers.add_parser("impact", help="Analyze blast radius of a symbol", parents=[base_parser])
    impact_parser.add_argument("symbol", help="Symbol name")
    
    # Domain Intelligence Commands
    subparsers.add_parser("guard-map", help="Map guards to protected routes", parents=[base_parser])
    
    mut_parser = subparsers.add_parser("mutation-map", help="Show data read/write/delete flows", parents=[base_parser])
    mut_parser.add_argument("--focus", help="Focus on a domain (e.g. payment, user)")
    
    subparsers.add_parser("schema-usage", help="Map field/key usage", parents=[base_parser])
    subparsers.add_parser("unused-fields", help="Detect written but unread fields", parents=[base_parser])
    subparsers.add_parser("dup-logic", help="Detect duplicate business logic", parents=[base_parser])
    subparsers.add_parser("contracts", help="Map FE/BE request contracts", parents=[base_parser])
    subparsers.add_parser("state-flow", help="Infer status/state transitions", parents=[base_parser])
    
    rep_parser = subparsers.add_parser("report", help="Generate full domain audit report", parents=[base_parser])
    rep_parser.add_argument("--focus", help="Focus on a domain")
    
    # Rename command
    rename_parser = subparsers.add_parser("rename-preview", help="Preview effect of renaming a symbol", parents=[base_parser])
    rename_parser.add_argument("symbol", help="Symbol name")
    
    subparsers.add_parser("orphan-routes", help="Identify routes lacking functional handlers", parents=[base_parser])
    
    # Export
    export_parser = subparsers.add_parser("export", help="Export index to various formats", parents=[base_parser])
    export_parser.add_argument("format", choices=["json", "md", "html", "mermaid"], help="Format to export")
    export_parser.add_argument("--output", help="Output file path")

    # Advanced Intelligence
    subparsers.add_parser("guard-coverage", help="Measure route protection coverage", parents=[base_parser])
    route_health_parser = subparsers.add_parser("route-health", help="Profile route health and vulnerability", parents=[base_parser])
    route_health_parser.add_argument("--focus", help="Focus on a specific route/keyword")
    
    cleanup_parser = subparsers.add_parser("cleanup-plan", help="Prioritize refactoring and cleanup tasks", parents=[base_parser])
    cleanup_parser.add_argument("--safe-only", action="store_true", help="Show only low-risk cleanup candidates")

    # Live & Comparative
    subparsers.add_parser("watch", help="Live-refresh index on file changes", parents=[base_parser])
    diff_parser = subparsers.add_parser("diff", help="Compare current index vs previous scan", parents=[base_parser])
    diff_parser.add_argument("--git", action="store_true", help="Compare against git changes")
    
    # Flow command
    flow_parser = subparsers.add_parser("flow", help="Trace high-level operational flow", parents=[base_parser])
    flow_parser.add_argument("symbol", help="Symbol or route path")

    # Bootstrap & Doctor
    subparsers.add_parser("doctor", help="Check environment and dependencies", parents=[base_parser])
    subparsers.add_parser("bootstrap", help="Repair/Install missing dependencies", parents=[base_parser])

    # Snapshots & Baselines
    snap_parser = subparsers.add_parser("snapshot", help="Manage structural code baselines", parents=[base_parser])
    snap_sub = snap_parser.add_subparsers(dest="snap_cmd")
    snap_save = snap_sub.add_parser("save", help="Save current state as a baseline")
    snap_save.add_argument("name", help="Snapshot name")
    snap_sub.add_parser("list", help="List saved snapshots")
    snap_diff = snap_sub.add_parser("diff", help="Compare snapshots")
    snap_diff.add_argument("old", help="Older snapshot name")
    snap_diff.add_argument("new", nargs="?", help="Newer snapshot (defaults to current)")

    # Result Tuning
    tune_parser = subparsers.add_parser("tune", help="Override analysis results", parents=[base_parser])
    tune_sub = tune_parser.add_subparsers(dest="tune_cmd")
    tune_ignore = tune_sub.add_parser("ignore", help="Suppress a symbol from all results")
    tune_ignore.add_argument("symbol")
    tune_demote = tune_sub.add_parser("demote", help="Reduce the risk/hotspot score of a symbol")
    tune_demote.add_argument("symbol")
    tune_pin = tune_sub.add_parser("pin", help="Always show this symbol at the top")
    tune_pin.add_argument("symbol")
    tune_note = tune_sub.add_parser("note", help="Add a manual audit note to a symbol")
    tune_note.add_argument("symbol")
    tune_note.add_argument("text", help="Note content")
    tune_sub.add_parser("list", help="List all active tuning rules")

    # Playbooks
    play_parser = subparsers.add_parser("playbook", help="Run predefined audit playbooks", parents=[base_parser])
    play_parser.add_argument("name", choices=["auth-audit", "payment-audit", "cleanup-audit", "release-audit"], help="Playbook to run")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    fmt = CLIFormatter()

    if args.command == "watch":
        from scanthis.watch import start_watch
        fmt.console.print(Panel(f"[bold green]WATCHING: {os.path.abspath(path)}[/bold green]\n[dim]Press Ctrl+C to stop[/dim]", expand=False))
        
        def on_change(file_path):
            fmt.console.print(f"[dim]Change detected: {os.path.basename(file_path)}[/dim]")
            get_repo(path, force_scan=False)
            fmt.console.print("[bold green]Index refreshed.[/bold green]")
        start_watch(path, on_change)
        return

    # Initialize Repository Context
    force_scan = (args.command == "scan")
    allow_auto_scan = (args.command != "diff")
    indexer = get_repo(path, force_scan=force_scan, allow_auto_scan=allow_auto_scan)
    if not indexer:
        return 1
    
    api = QueryAPI(indexer)
    viz = GraphVisualizer()

    if args.command == "scan":
        fmt.console.print(f"[bold green]Scan complete.[/bold green]")
        return

    elif args.command == "find":
        results = api.find_definition(args.keyword)
        if args.json: print(fmt.to_json(results))
        else: fmt.find_results(args.keyword, results)

    elif args.command == "list":
        symbol_type = args.type
        symbols = []
        if symbol_type == "func": symbols = api.functions()
        elif symbol_type == "class": symbols = api.classes()
        elif symbol_type == "route": symbols = api.routes()
        elif symbol_type == "event": symbols = api.events()
        elif symbol_type == "api": symbols = api.list_api()

        if args.json: print(fmt.to_json(symbols))
        else: fmt.list_symbols(symbols, symbol_type.upper())

    elif args.command == "usage":
        usages = api.find_usage(args.symbol)
        if args.json: print(fmt.to_json(usages))
        else: fmt.usage_results(args.symbol, usages)

    elif args.command == "inspect" or args.command == "explain":
        data = api.explain(args.symbol, full=getattr(args, 'full', False))
        if args.json: print(fmt.to_json(data))
        else: fmt.explain_results(args.symbol, data)

    elif args.command == "trace":
        tree = api.trace(args.symbol)
        if args.json: rprint(fmt.to_json(tree))
        else:
            fmt.console.print(Panel(f"[bold cyan]TRACE: {args.symbol}[/bold cyan]", expand=False))
            fmt.console.print(viz.to_ascii(tree))

    elif args.command == "graph":
        tree = api.get_call_graph(args.symbol)
        if args.json: rprint(fmt.to_json(tree))
        else: fmt.console.print(viz.to_ascii(tree))

    elif args.command == "dead-code":
        dead = indexer.get_dead_code()
        if args.json: print(fmt.to_json(dead))
        else: fmt.dead_code_results(dead)

    elif args.command == "hotspots":
        results = api.hotspots()
        if getattr(args, 'exclude_trivial', False):
            results = [r for r in results if not r.get('is_trivial')]
        if args.json: print(fmt.to_json(results))
        else: fmt.hotspots_results(results, show_signals=getattr(args, 'show_signals', False))

    elif args.command == "risk":
        results = api.risk()
        if args.json: print(fmt.to_json(results))
        else: fmt.risk_results(results)

    elif args.command == "guard-coverage":
        data = api.guard_coverage()
        if args.json: print(fmt.to_json(data))
        else: fmt.guard_coverage_results(data)

    elif args.command == "route-health":
        data = api.route_health(focus=getattr(args, 'focus', None))
        if args.json: print(fmt.to_json(data))
        else: fmt.route_health_results(data)

    elif args.command == "cleanup-plan":
        data = api.cleanup_plan(safe_only=getattr(args, 'safe_only', False))
        if args.json: print(fmt.to_json(data))
        else: fmt.cleanup_plan_results(data)

    elif args.command == "snapshot":
        if not getattr(args, 'snap_cmd', None):
            snap_parser.print_help()
            return
        from .snapshot import SnapshotManager
        sm = SnapshotManager(api.root_dir)
        if args.snap_cmd == "save":
            sm.save_snapshot(api, args.name)
            fmt.console.print(f"[bold green]Snapshot '{args.name}' saved.[/bold green]")
        elif args.snap_cmd == "list":
            fmt.snapshot_list_results(sm.list_snapshots())
        elif args.snap_cmd == "diff":
            s1 = sm.load_snapshot(args.old)
            if not s1: 
                fmt.console.print(f"[red]Error: Snapshot '{args.old}' not found.[/red]")
                return 1
            if args.new:
                s2 = sm.load_snapshot(args.new)
            else:
                s2 = {'summary': sm._build_summary(api)}
            
            diff = sm.diff_snapshots(s1, s2)
            if args.json: print(fmt.to_json(diff))
            else:
                fmt.console.print(Panel(f"[bold cyan]SNAPSHOT DIFF: {args.old} -> {args.new or 'current'}[/bold cyan]"))
                for cat, d in diff.items():
                    if d['added'] or d['removed'] or d['changed']:
                        fmt.console.print(f"\n[bold]{cat.upper()}[/bold]")
                        for a in d['added']: fmt.console.print(f"  [green]+ {a['name']}[/green]")
                        for r in d['removed']: fmt.console.print(f"  [red]- {r['name']}[/red]")
                        for c in d['changed']: fmt.console.print(f"  [yellow]~ {c['name']}[/yellow] ({c['old']} -> {c['new']})")

    elif args.command == "tune":
        if not getattr(args, 'tune_cmd', None):
            tune_parser.print_help()
            return
        if args.tune_cmd == "ignore":
            api.tuning.ignore(args.symbol)
            fmt.console.print(f"[green]Symbol '{args.symbol}' ignored.[/green]")
        elif args.tune_cmd == "demote":
            api.tuning.demote(args.symbol)
            fmt.console.print(f"[green]Symbol '{args.symbol}' demoted.[/green]")
        elif args.tune_cmd == "pin":
            api.tuning.pin(args.symbol)
            fmt.console.print(f"[green]Symbol '{args.symbol}' pinned.[/green]")
        elif args.tune_cmd == "note":
            api.tuning.add_note(args.symbol, args.text)
            fmt.console.print(f"[green]Note added to '{args.symbol}'.[/green]")
        elif args.tune_cmd == "list":
            fmt.tuning_list_results(api.tuning.list_rules())

    elif args.command == "playbook":
        # Temporary runner for playbooks
        if args.name == "auth-audit":
            fmt.console.print("[bold cyan]PLAYBOOK: Auth Audit[/bold cyan]")
            fmt.guard_coverage_results(api.guard_coverage())
            fmt.risk_results([r for r in api.risk(limit=50) if r['symbol']['family'] == 'security'])
        elif args.name == "cleanup-audit":
            fmt.console.print("[bold cyan]PLAYBOOK: Cleanup Audit[/bold cyan]")
            fmt.cleanup_plan_results(api.cleanup_plan())
        elif args.name == "payment-audit":
            fmt.console.print("[bold cyan]PLAYBOOK: Payment Audit[/bold cyan]")
            fmt.mutation_map(api.mutation_map())
            fmt.route_health_results(api.route_health(focus="payment"))
            fmt.risk_results([r for r in api.risk(limit=50) if any(kw in r['symbol']['name'].lower() for kw in ['payment', 'pembayaran', 'tagihan', 'checkout'])])
        elif args.name == "release-audit":
            fmt.console.print("[bold cyan]PLAYBOOK: Pre-release Audit[/bold cyan]")
            fmt.risk_results(api.risk(limit=10))
            fmt.route_health_results(api.route_health())

    elif args.command == "impact":
        callers = api.impact(args.symbol)
        if args.json: print(fmt.to_json(callers))
        else: fmt.impact_results(args.symbol, callers)

    elif args.command == "rename-preview":
        results = api.rename_preview(args.symbol)
        if args.json: print(fmt.to_json(results))
        else: fmt.rename_preview(args.symbol, results)

    elif args.command == "entrypoints":
        results = api.entrypoints()
        if args.json: print(fmt.to_json(results))
        else: fmt.entrypoint_results(results)

    elif args.command == "complexity":
        report = api.complexity_report()
        if args.json: print(fmt.to_json(report))
        else: fmt.complexity_results(report)
            
    elif args.command == "orphan-routes":
        orphans = api.orphan_routes()
        if args.json: print(fmt.to_json(orphans))
        else: fmt.orphan_results(orphans)

    elif args.command == "diff":
        old_symbols = list(api.indexer.symbols) # Clone old state
        fmt.console.print("[dim]Comparing against previous state...[/dim]")
        
        # Fresh scan into current indexer
        api.indexer.symbols = [] 
        api.indexer.calls = []
        scanner = CodeScanner()
        files = scanner.scan(path)
        for f_path, lang in files:
            api.indexer.index_file(f_path, lang)
        
        diff_data = api.calculate_diff(old_symbols)
        if args.json: print(fmt.to_json(diff_data))
        else: fmt.diff_results(diff_data)

    elif args.command == "guard-map":
        data = api.guard_map()
        if args.json: print(fmt.to_json(data))
        else: fmt.guard_map(data)

    elif args.command == "mutation-map":
        data = api.mutation_map()
        if args.json: print(fmt.to_json(data))
        else: fmt.mutation_map(data)

    elif args.command == "schema-usage":
        data = api.schema_usage()
        if args.json: print(fmt.to_json(data))
        else: fmt.schema_usage(data)

    elif args.command == "unused-fields":
        data = api.unused_fields()
        if args.json: print(fmt.to_json(data))
        else: fmt.unused_fields(data)

    elif args.command == "dup-logic":
        data = api.dup_logic()
        if args.json: print(fmt.to_json(data))
        else: fmt.dup_logic(data)

    elif args.command == "contracts":
        data = api.contracts()
        if args.json: print(fmt.to_json(data))
        else: fmt.contracts(data)

    elif args.command == "state-flow":
        data = api.state_flow()
        if args.json: print(fmt.to_json(data))
        else: fmt.state_flow(data)

    elif args.command == "report":
        data = api.aggregate_report(focus=getattr(args, 'focus', None))
        if args.json: print(fmt.to_json(data))
        else: fmt.aggregate_report(data)

    elif args.command == "stats":
        stats = api.stats()
        if args.json: print(fmt.to_json(stats))
        else: fmt.stats_results(stats)

    elif args.command == "flow":
        data = api.trace(args.symbol, depth=4)
        if args.json: rprint(fmt.to_json(data))
        else:
            fmt.console.print(Panel(f"[bold cyan]FLOW: {args.symbol}[/bold cyan]", expand=False))
            fmt.console.print(viz.to_ascii(data))

    elif args.command == "doctor":
        results = run_doctor()
        fmt.console.print(Panel("[bold cyan]SCANTHIS DOCTOR[/bold cyan]", expand=False))
        for r in results: fmt.console.print(f"  - {r}")

    elif args.command == "bootstrap":
        if bootstrap(): fmt.console.print("[bold green]Environment is ready.[/bold green]")

if __name__ == "__main__":
    main()
