import json
import os
import difflib

class ExplanationFactory:
    """Produces structured, category-specific explanations for symbols."""
    
    PHRASE_BANK = {
        'security': {
            'matters': [
                "critical access-control boundary protecting internal logic",
                "mistakes here can weaken security across several endpoints",
                "sits at a sensitive boundary requiring strict validation"
            ],
            'higher': ["auth-bound logic", "shared security guard", "privileged access site"],
            'lower': ["local-only check", "redundant validation"]
        },
        'data-mutation': {
            'matters': [
                "directly alters or updates stored application state",
                "central data mutation path; failure can cause state corruption",
                "incorrect logic here can lead to inconsistent database records"
            ],
            'higher': ["direct state mutation", "public update endpoint", "complex mutation logic"],
            'lower': ["idempotent update", "low-impact data change"]
        },
        'destructive-action': {
            'matters': [
                "permanently removes or destroys stored data",
                "critical destructive action with no automated recovery in many flows",
                "sensitive removal path; unauthorized access leads to data loss"
            ],
            'higher': ["destructive deletion logic", "admin-scoped removal", "public delete route"],
            'lower': ["soft-delete logic", "trash-bin intermediate"]
        },
        'public-api': {
            'matters': [
                "publicly reachable interface exposed to external requests",
                "entrypoint into the system handlers; sits at the network perimeter",
                "external boundary where input validation is most critical"
            ],
            'higher': ["public route exposure", "complex handler logic", "wide request surface"],
            'lower': ["read-only endpoint", "internal-only proxy"]
        },
        'infra': {
            'matters': [
                "core infrastructure or startup logic; affects whole-system availability",
                "central initialization path for multiple subsystems",
                "foundational logic that many high-level flows depend on"
            ],
            'higher': ["startup critical path", "complex infra setup", "high fan-out"],
            'lower': ["secondary setup task", "deferred initialization"]
        },
        'io-infra': {
            'matters': [
                "shared data-loading or IO infrastructure",
                "failures here can disrupt data flow across multiple paths",
                "centralized IO helper with broad read visibility"
            ],
            'higher': ["broad IO reuse", "complex data parsing", "central data-access site"],
            'lower': ["read-only helper", "caching layer logic", "thin IO wrapper"]
        },
        'formatter': {
            'matters': [
                "affects presentation consistency across multiple UI screens",
                "centralized formatting helper for consistent data display",
                "reused presentation logic; affects visual correctness"
            ],
            'higher': ["widespread presentation reuse", "complex formatting logic"],
            'lower': ["pure formatter", "no side effects", "simple presentation logic"]
        },
        'utility': {
            'matters': [
                "general-purpose helper with broad internal utility",
                "shared logic used to simplify common internal tasks",
                "reused utility improving internal code consistency"
            ],
            'higher': ["broad internal reuse", "complex utility logic"],
            'lower': ["pure utility", "low local complexity", "thin helper wrapper"]
        }
    }

    @classmethod
    def build_risk_explanation(cls, s, score, rules, fan_in):
        family = s.get('family', 'utility')
        meta = s.get('metadata', {})
        matters_list = cls.PHRASE_BANK.get(family, cls.PHRASE_BANK['utility'])['matters']
        matters = matters_list[hash(s['name']) % len(matters_list)]
        
        why_higher = []
        why_lower = []
        
        # Reasons for higher
        if meta.get('is_auth_guard'): why_higher.append("auth-bound logic")
        if meta.get('is_destructive'): why_higher.append("destructive mutation")
        if meta.get('is_financial'): why_higher.append("financial logic impact")
        if fan_in > 10: why_higher.append(f"broad impact (used by {fan_in} callers)")
        if s.get('complexity', 0) > 15: why_higher.append("high local complexity")
        
        # Reasons for lower
        if s.get('is_trivial'): why_lower.append("logic is simple/pure")
        if meta.get('is_read_only') and family != 'security': why_lower.append("read-only operation")
        if not s.get('is_public'): why_lower.append("not publicly exposed")
        if family == 'formatter': why_lower.append("presentation-only helper")

        return {
            'why_matters': matters,
            'why_higher': why_higher,
            'why_lower': why_lower
        }

    @classmethod
    def build_hotspot_explanation(cls, s, score, signals):
        family = s.get('family', 'utility')
        is_trivial = s.get('is_trivial', False)
        
        if is_trivial:
            why = "ranked lower: simple formatter or trivial helper"
        elif family == 'security':
            why = "critical security boundary or authentication guard"
        elif family == 'data-mutation' or family == 'destructive-action':
            why = "central mutation path or destructive state handler"
        elif family == 'public-api':
            why = "public network entrypoint into application handlers"
        elif family == 'infra' or family == 'io-infra':
            why = "core infrastructure or shared IO architecture"
        else:
            why = "central utility with high internal connectivity"
            
        return why

class QueryAPI:
    def __init__(self, indexer, root_dir=None):
        self.indexer = indexer
        self.root_dir = root_dir or os.getcwd()
        from .tuning import TuningManager
        from .scanner import CodeScanner
        self.tuning = TuningManager(self.root_dir)
        self.scanner = CodeScanner()
        self.scanner.load_ignore_file(self.root_dir)

    def _is_ignored(self, file_path):
        return self.scanner.should_ignore(file_path, self.root_dir)

    def functions(self):
        return [s for s in self.indexer.symbols if s['type'] in {'function', 'method'} and not self._is_ignored(s['file'])]

    def classes(self):
        return [s for s in self.indexer.symbols if s['type'] == 'class' and not self._is_ignored(s['file'])]

    def routes(self):
        return [s for s in self.indexer.symbols if s['type'] == 'route']

    def events(self):
        return [s for s in self.indexer.symbols if s['type'] == 'event']

    def find_definition(self, keyword):
        exact = [s for s in self.indexer.symbols if s['name'] == keyword]
        related = [s for s in self.indexer.symbols if keyword.lower() in s['name'].lower() and s['name'] != keyword]
        files = list(set(s['file'] for s in exact + related))
        return {
            'exact': exact,
            'related': related,
            'files': files
        }

    def _find_exact_symbol(self, name, file_path=None):
        for s in self.indexer.symbols:
            if s['name'] == name:
                if file_path is None or s['file'] == file_path:
                    return s
        return None

    def find_usage(self, symbol_name):
        # Filter out noise callers
        usages = [c for c in self.indexer.calls if c['callee'] == symbol_name]
        return [u for u in usages if u['caller'] not in self.indexer.noise_tokens]
    def trace(self, symbol_name, depth=3):
        """
        Trace the path from UI/Route to this symbol if possible. 
        """
        return self.get_call_graph(symbol_name, depth)

    def risk(self, limit=7):
        """Analyze risk using rule-based scoring and evidence collection."""
        called_counts = self._get_called_counts()
        results = []
        
        for s in self.indexer.symbols:
            if self._is_ignored(s['file']): continue
            score = 0
            evidence = []
            rules = []
            tags = set(s.get('tags', []))
            family = s.get('family', 'utility')
            meta = s.get('metadata', {})
            fan_in = called_counts.get(s['name'], 0)
            
            # Base family-based scoring
            if family == 'security':
                score += 40
                rules.append('auth-boundary')
                evidence.append('handles session or access control')
            elif family == 'destructive-action':
                score += 45
                rules.append('destructive-deletion')
                evidence.append('permanently removes stored state')
            elif family == 'data-mutation':
                score += 30
                rules.append('state-mutation')
                evidence.append('modifies application or database state')
            elif family == 'public-api':
                score += 20
                rules.append('public-entrypoint')
                evidence.append('exposed through network boundary')
            elif family == 'io-infra':
                score += 15
                rules.append('io-infra')
                evidence.append('shared data loading infrastructure')

            # Metadata multipliers
            if meta.get('is_financial'):
                score += 30
                rules.append('privileged-financial')
                evidence.append('involved in business-critical financial logic')
            
            if meta.get('is_auth_guard'):
                score += 15
                rules.append('auth-guard')
                evidence.append('guards access to multiple routes')

            # Fan-in boost
            if fan_in > 10:
                score += 10
                evidence.append(f'broad structural impact (used by {fan_in} sites)')

            # Triviality / Read-only Suppression
            if s.get('is_trivial'):
                score = min(score, 25) # Cap trivial ones
                evidence.append('score limited: trivial logic or helper')
            
            if meta.get('is_read_only') and family != 'security':
                score = int(score * 0.7)
                evidence.append('risk reduced: read-only path')

            if score > 0:
                explanation = ExplanationFactory.build_risk_explanation(s, score, rules, fan_in)
                results.append({
                    'symbol': s,
                    'score': score,
                    'confidence': 'high' if len(rules) > 1 else 'medium',
                    'evidence': evidence,
                    'matched_rules': rules,
                    'categories': [family] + list(tags),
                    'why_matters': explanation['why_matters'],
                    'why_higher': explanation['why_higher'],
                    'why_lower': explanation['why_lower'],
                    'is_trivial': s.get('is_trivial', False)
                })
        
        results.sort(key=lambda x: x['score'], reverse=True)
        return results[:limit]

    def hotspots(self, limit=7):
        """Analyze hotspots using multi-signal complexity and connectivity."""
        called_counts = self._get_called_counts()
        results = []
        
        for s in self.indexer.symbols:
            if self._is_ignored(s['file']): continue
            complexity = s.get('complexity', 1)
            fan_in = called_counts.get(s['name'], 0)
            family = s.get('family', 'utility')
            is_trivial = s.get('is_trivial', False)
            
            # Scoring logic
            score = complexity * 1.5 + fan_in * 3.5
            signals = []
            
            if fan_in > 15:
                signals.append('extremely high fan-in')
            elif fan_in > 5:
                signals.append('high internal connectivity')
                
            if complexity > 25:
                signals.append('critical local complexity')
            elif complexity > 10:
                signals.append('significant logic density')
                
            if family in ['security', 'destructive-action', 'infra']:
                signals.append(f'central {family} role')
                score += 20
            
            if is_trivial:
                score = score * 0.4 
                
            why = ExplanationFactory.build_hotspot_explanation(s, score, signals)

            results.append({
                'symbol': s,
                'score': int(score),
                'confidence': 'high' if score > 50 else 'medium',
                'signals': signals,
                'why': why,
                'is_trivial': is_trivial,
                'why_not_higher': ["trivial helper" if is_trivial else None, "read-only path" if s.get('metadata', {}).get('is_read_only') else None]
            })
            
        results.sort(key=lambda x: x['score'], reverse=True)
        return results[:limit]

    def _get_called_counts(self):
        counts = {}
        for c in self.indexer.calls:
            counts[c['callee']] = counts.get(c['callee'], 0) + 1
        return counts

    def explain(self, symbol_name, full=False):
        """Provide a unified explanation for a symbol."""
        risk_data = [r for r in self.risk(limit=100) if r['symbol']['name'] == symbol_name]
        hotspot_data = [h for h in self.hotspots(limit=100) if h['symbol']['name'] == symbol_name]
        
        report = {
            'risk': risk_data[0] if risk_data else None,
            'hotspot': hotspot_data[0] if hotspot_data else None,
            'summary': self.find_definition(symbol_name),
            'usages': self.find_usage(symbol_name),
            'full': full
        }
        
        if full:
            report['impact'] = self.impact(symbol_name)
            report['trace'] = self.trace(symbol_name)
            
        return report

    def entrypoints(self):
        """List public surface areas and startup logic."""
        results = [s for s in self.indexer.symbols if (s.get('is_public') or s['role_hint'] == 'entrypoint') and not self._is_ignored(s['file'])]
        return sorted(results, key=lambda x: (not x.get('is_public'), x['file']))

    def complexity_report(self):
        """Analyze structural density and highlight top complex areas."""
        symbols = [s for s in self.indexer.symbols if s['type'] in {'function', 'class'} and not self._is_ignored(s['file'])]
        if not symbols:
            return {'avg': 0, 'top': [], 'distribution': {}}
        
        avg = sum(s.get('complexity', 1) for s in symbols) / len(symbols)
        ranked = sorted(symbols, key=lambda x: x.get('complexity', 1), reverse=True)
        
        # Simple distribution
        dist = {'low': 0, 'medium': 0, 'high': 0, 'critical': 0}
        for s in symbols:
            c = s.get('complexity', 1)
            if c < 5: dist['low'] += 1
            elif c < 15: dist['medium'] += 1
            elif c < 30: dist['high'] += 1
            else: dist['critical'] += 1
            
        return {
            'avg': avg,
            'top': ranked[:15],
            'distribution': dist
        }

    def list_api(self):
        """Identify internal API calls and external request boundaries."""
        # Find symbols that look like API clients or request handlers
        results = [s for s in self.indexer.symbols if 'api' in s['name'].lower() or s['role_hint'] == 'entrypoint']
        return results

    def impact(self, symbol_name, max_depth=5):
        """Calculate transitive blast radius (who depends on this)."""
        callers = []
        visited = set()
        
        def find_callers(target, current_depth):
            if current_depth > max_depth or target in visited:
                return
            visited.add(target)
            
            # Find direct callers
            direct = [c for c in self.indexer.calls if c['callee'] == target]
            for c in direct:
                callers.append(c)
                find_callers(c['caller'], current_depth + 1)
        
        find_callers(symbol_name, 1)
        return callers

    def orphan_routes(self):
        """Identify routes that likely lack a functional implementation."""
        routes = [s for s in self.indexer.symbols if s['type'] == 'route']
        orphans = []
        for r in routes:
            # Heuristic: if a route symbol's name is just the path and method, 
            # and we can't find a corresponding function with logic in the same file
            handler_name = r['name'].split()[-1]
            handler = self._find_exact_symbol(handler_name, r['file'])
            if not handler or handler.get('is_trivial'):
                orphans.append(r)
        return orphans

    def rename_preview(self, symbol_name):
        """Find all definitions and usages for a rename preview."""
        defs = [s for s in self.indexer.symbols if s['name'] == symbol_name]
        usages = [c for c in self.indexer.calls if c['callee'] == symbol_name]
        return {
            'definitions': defs,
            'usages': usages
        }

    def calculate_diff(self, old_symbols):
        """Compare current symbols with an old symbol list."""
        current_symbols = self.indexer.symbols
        
        # Helper to create a comparison key
        def get_key(s):
            return f"{s['file']}:{s['name']}:{s['type']}"
            
        old_map = {get_key(s): s for s in old_symbols}
        current_map = {get_key(s): s for s in current_symbols}
        
        added = []
        deleted = []
        modified = []
        
        # Check for added and modified
        for key, curr in current_map.items():
            if key not in old_map:
                added.append(curr)
            else:
                old = old_map[key]
                # Compare critical properties
                diffs = []
                if curr.get('complexity', 0) != old.get('complexity', 0):
                    diffs.append(f"complexity: {old.get('complexity', 0)} -> {curr.get('complexity', 0)}")
                if curr.get('line') != old.get('line'):
                    diffs.append(f"line: {old.get('line')} -> {curr.get('line')}")
                if curr.get('family') != old.get('family'):
                    diffs.append(f"family: {old.get('family')} -> {curr.get('family')}")
                
                # Content diff
                old_body = old.get('body', "")
                curr_body = curr.get('body', "")
                if old_body != curr_body:
                    diff_lines = list(difflib.unified_diff(
                        old_body.splitlines(),
                        curr_body.splitlines(),
                        fromfile='before',
                        tofile='after',
                        lineterm=''
                    ))
                    if diff_lines:
                        modified.append({
                            'symbol': curr,
                            'changes': diffs,
                            'text_diff': "\n".join(diff_lines[2:]) # Skip headers
                        })
                    elif diffs: # Only metadata changed
                         modified.append({
                            'symbol': curr,
                            'changes': diffs
                        })
                elif diffs: # Only metadata changed
                    modified.append({
                        'symbol': curr,
                        'changes': diffs
                    })
                    
        # Check for deleted
        for key, old in old_map.items():
            if key not in current_map:
                deleted.append(old)
                
        return {
            'added': added,
            'deleted': deleted,
            'modified': modified
        }

    def guard_map(self):
        """Map guards to the routes/functions they protect."""
        symbols = self.indexer.symbols
        guards_to_targets = {}
        
        for s in symbols:
            if s.get('guards'):
                for g in s['guards']:
                    if g not in guards_to_targets:
                        guards_to_targets[g] = {
                            'name': g,
                            'type': 'auth-guard' if any(kw in g.lower() for kw in ['auth', 'user', 'session', 'login', 'token']) else 'precondition',
                            'protects': []
                        }
                    guards_to_targets[g]['protects'].append({
                        'name': s['name'],
                        'type': s['type'],
                        'file': s['file'],
                        'line': s['line']
                    })
        return list(guards_to_targets.values())

    def mutation_map(self):
        """Classify data mutations by domain and type."""
        symbols = self.indexer.symbols
        mutations = []
        
        for s in symbols:
            # Type classification based on name and signals
            m_type = "read-only"
            tags = s.get('tags', [])
            
            if s.get('metadata', {}).get('is_destructive'): m_type = "delete"
            elif "state-mutation" in s.get('signals', []): m_type = "update"
            elif any(kw in s['name'].lower() for kw in ['create', 'insert', 'add']): m_type = "create"
            elif any(kw in s['name'].lower() for kw in ['approve', 'accept']): m_type = "approve"
            elif any(kw in s['name'].lower() for kw in ['reject', 'deny']): m_type = "reject"
            
            # Map to likely entity
            entity = "generic"
            for domain in ['user', 'payment', 'pembayaran', 'tagihan', 'barang', 'bank', 'order']:
                if domain in s['name'].lower() or any(domain in sig for sig in s.get('signals', [])):
                    entity = domain
                    break
                    
            if m_type != "read-only":
                mutations.append({
                    'symbol': s['name'],
                    'type': m_type,
                    'file': s['file'],
                    'line': s['line'],
                    'entity': entity.upper()
                })
        return mutations

    def schema_usage(self):
        """Map field usage across the codebase."""
        symbols = self.indexer.symbols
        usage_map = {}
        noise_fields = {
            'found', 'seen', 'regexes', 'route', 'detected', 'matches', 
            'parts', 'item', 'reason', 'file', 'line', 'score', 'count',
            'visited', 'results', 'data', 'meta', 'summary', 'status_code'
        }
        
        for s in symbols:
            if self._is_ignored(s['file']): continue
            for field in s.get('field_usage', []):
                name = field['field']
                if name.lower() in noise_fields or name.startswith('_'):
                    continue
                if name not in usage_map:
                    usage_map[name] = {'reads': [], 'writes': [], 'creates': [], 'likely_domain': 'unknown'}
                
                op_type = field['type'] + 's' # read -> reads
                usage_map[name][op_type].append({
                    'file': s['file'],
                    'line': field['line'],
                    'symbol': s['name']
                })
                
                # Infer domain from symbol name
                for domain in ['user', 'pembayaran', 'tagihan', 'barang', 'bank']:
                    if domain in s['name'].lower():
                        usage_map[name]['likely_domain'] = domain
                        
        return usage_map

    def unused_fields(self):
        """Find fields that are written but rarely read."""
        usage = self.schema_usage()
        unused = []
        
        for field, stats in usage.items():
            writes = len(stats['writes']) + len(stats['creates'])
            reads = len(stats['reads'])
            
            if writes > 0 and reads == 0:
                confidence = "high"
                # Filter out likely dynamic framework fields
                if field in {'id', 'type', 'key', 'meta', 'data', 'props'}:
                    confidence = "low (dynamic suspected)"
                
                unused.append({
                    'field': field,
                    'confidence': confidence,
                    'writes': writes,
                    'domain': stats['likely_domain']
                })
        return unused

    def dup_logic(self):
        """Detect duplicate business logic using structural fingerprints."""
        symbols = self.indexer.symbols
        clusters = {}
        
        for s in symbols:
            if s.get('is_trivial'): continue
            fp = s.get('fingerprint')
            if not fp: continue
            
            if fp not in clusters:
                clusters[fp] = []
            clusters[fp].append(s)
            
        duplicates = []
        for fp, syms in clusters.items():
            if len(syms) > 1:
                duplicates.append({
                    'fingerprint': fp,
                    'symbols': [{
                        'name': s['name'],
                        'file': s['file'],
                        'line': s['line']
                    } for s in syms],
                    'reason': "identical structural fingerprint"
                })
        return duplicates

    def state_flow(self):
        """Infer state transitions from assignments and comparisons."""
        usage = self.schema_usage()
        transitions = []
        
        # Look for status-like fields
        for field, stats in usage.items():
            if any(kw in field.lower() for kw in ['status', 'stage', 'state', 'phase']):
                # We look at writes to see "where" it changes
                for w in stats['writes'] + stats['creates']:
                    # This is heuristic: the value assigned is often on the same line
                    # We can't easily see the value without the snippet, but we can link the symbol
                    transitions.append({
                        'domain': stats['likely_domain'].upper(),
                        'field': field,
                        'via': w['symbol'],
                        'location': f"{w['file']}:{w['line']}"
                    })
        return transitions

    def contracts(self):
        """Map probable request/response contracts."""
        # This is a complex heuristic: aligning FE 'fetch' fields with BE 'req.body' fields
        symbols = self.indexer.symbols
        contracts = []
        
        # 1. Group by route
        routes = [s for s in symbols if s['type'] == 'route']
        for r in routes:
            # Look for field usage in the handler
            handler_name = r['name'].split()[-1]
            handler = self._find_exact_symbol(handler_name, r['file'])
            be_fields = []
            if handler:
                be_fields = [f['field'] for f in handler.get('field_usage', []) if f['type'] == 'read']
            
            contracts.append({
                'route': r['name'],
                'backend_expects': [f for f in list(set(be_fields)) if f.lower() not in noise_fields],
                'frontend_sends': "inference pending (dynamic access)",
                'status': 'matched' if be_fields else 'unknown'
            })
        return contracts

    def aggregate_report(self, focus=None):
        """Combine all domain analyses into a single report."""
        stats = self.stats()
        guards = self.guard_map()
        mutations = self.mutation_map()
        unused = self.unused_fields()
        dups = self.dup_logic()
        states = self.state_flow()
        
        # Filtering if focus is provided
        if focus:
            mutations = [m for m in mutations if focus.lower() in m['entity'].lower()]
            unused = [u for u in unused if focus.lower() in (u.get('domain') or '').lower()]
            
        return {
            'stats': stats,
            'guards': guards[:10],
            'mutations_summary': mutations[:10],
            'unused_fields': unused[:10],
            'duplicates': dups[:10],
            'state_flow': states[:10]
        }

    def stats(self):
        symbols = self.indexer.symbols
        comp = self.complexity_report()
        return {
            'total_files': len(set(s['file'] for s in symbols)),
            'total_functions': len([s for s in symbols if s['type'] in {'function', 'method'}]),
            'total_classes': len([s for s in symbols if s['type'] == 'class']),
            'total_routes': len([s for s in symbols if s['role_hint'] == 'entrypoint']),
            'total_events': len([s for s in symbols if 'event' in s.get('tags', [])]),
            'total_symbols': len(symbols),
            'dead_code_count': len(self.indexer.get_dead_code()),
            'top_files_by_func': self._get_top_files(symbols, 'function'),
            'avg_complexity': comp['avg'],
            'hotspots': self.hotspots(limit=3),
            'risk_summary': self.risk(limit=3),
            'complexity_dist': comp['distribution']
        }

    def _get_top_files(self, symbols, sym_type, limit=3):
        counts = {}
        for s in symbols:
            if sym_type in s['type']:
                f = s['file']
                counts[f] = counts.get(f, 0) + 1
        sorted_files = sorted(counts.items(), key=lambda x: x[1], reverse=True)
        return sorted_files[:limit]

    def get_call_graph(self, symbol_name, depth=3):
        """
        Builds a call tree for a given symbol.
        """
        graph = {'name': symbol_name, 'children': []}
        self._build_tree(symbol_name, graph, depth)
        return graph

    def _build_tree(self, symbol_name, current_node, depth):
        if depth <= 0:
            return
        
        # Find what this symbol calls
        calls_made = [c['callee'] for c in self.indexer.calls if c['caller'] == symbol_name]
        for callee in set(calls_made):
            child = {'name': callee, 'children': []}
            current_node['children'].append(child)
            self._build_tree(callee, child, depth - 1)
    def guard_coverage(self):
        """Measure route protection coverage."""
        routes = self.routes()
        guards = self.guard_map()
        
        # Map routes to their guards
        route_to_guards = {}
        for g in guards:
            for p in g['protects']:
                if p['type'] == 'route':
                    if p['name'] not in route_to_guards:
                        route_to_guards[p['name']] = []
                    route_to_guards[p['name']].append(g['name'])
        
        coverage = []
        for r in routes:
            r_guards = route_to_guards.get(r['name'], [])
            strength = "no clear protection found"
            
            if r_guards:
                if any(kw in "".join(r_guards).lower() for kw in ['auth', 'user', 'session', 'login', 'token']):
                    strength = "clear guard"
                else:
                    strength = "weak evidence"
            
            # Raise priority for sensitive routes
            priority = "normal"
            if any(kw in r['name'].lower() for kw in ['admin', 'delete', 'pembayaran', 'payment', 'user']):
                priority = "elevated"
                
            coverage.append({
                'route': r['name'],
                'file': r['file'],
                'line': r['line'],
                'guards': r_guards,
                'strength': strength,
                'priority': priority
            })
        return coverage

    def route_health(self, focus=None):
        """Compute a practical health status for each route."""
        coverage = self.guard_coverage()
        mutations = self.mutation_map()
        risk_list = self.risk(limit=500)
        risk_map = {r['symbol']['name']: r for r in risk_list}
        
        health_reports = []
        for c in coverage:
            if focus and focus.lower() not in c['route'].lower():
                continue
                
            route_name = c['route']
            m_data = next((m for m in mutations if m['symbol'] == route_name), None)
            r_data = risk_map.get(route_name)
            
            status = "healthy"
            reasons = []
            
            # Destructive + No Guard = Risky
            is_destructive = m_data and m_data['type'] in ['delete', 'reject']
            # Specific reasoning for destructive routes
            if is_destructive:
                if "admin" in route_name.lower():
                    reasons.append("unprotected admin deletion")
                    r_data['score'] += 20 if r_data else 0
                else:
                    reasons.append("unprotected destructive route")
            
            # Boost requireUser/requireAdmin if found as guards
            if any(kw in "".join(c['guards']).lower() for kw in ['admin']):
                status = "healthy" # It's guarded!
                reasons = ["protected admin route"]
            
            health_reports.append({
                'route': route_name,
                'status': status,
                'location': f"{c['file']}:{c['line']}",
                'protection': c['strength'],
                'mutation': m_data['type'] if m_data else "read-only",
                'risk_score': r_data['score'] if r_data else 0,
                'notes': reasons
            })
            
        return health_reports

    def cleanup_plan(self, safe_only=False):
        """Prioritize cleanup actions based on analysis."""
        dead_code = self.indexer.get_dead_code()
        unused_fields = self.unused_fields()
        dups = self.dup_logic()
        orphans = self.orphan_routes()
        
        plan = {
            'safe': [],
            'consolidate': [],
            'demote': [],
            'manual': [],
            'defer': []
        }
        
        # 1. Dead code mapping
        for d in dead_code:
            # If it's a small helper, it's safe
            if d.get('complexity', 0) < 5:
                plan['safe'].append({'item': d['name'], 'reason': 'dead code (trivial helper)', 'file': d['file']})
            else:
                plan['manual'].append({'item': d['name'], 'reason': 'dead code (significant logic)', 'file': d['file']})
                
        # 2. Duplicate logic
        for cluster in dups:
            plan['consolidate'].append({
                'family': cluster['symbols'][0]['name'],
                'copies': len(cluster['symbols']),
                'locations': [f"{s['file']}:{s['line']}" for s in cluster['symbols']]
            })
            
        # 3. Orphan routes
        for o in orphans:
            plan['manual'].append({'item': o['name'], 'reason': 'orphan route (no functional handler found)', 'file': o['file']})
            
        # 4. Unused fields
        for u in unused_fields:
            if u['confidence'] == 'high':
                plan['safe'].append({'item': f"field: {u['field']}", 'reason': 'written but never read', 'domain': u['domain']})
                
        if safe_only:
            return {
                'safe': plan['safe'],
                'consolidate': plan['consolidate'],
                'demote': [],
                'manual': [],
                'defer': []
            }
            
        return plan
