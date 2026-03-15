import json
import os
import hashlib
from .parser.python_parser import PythonParser
from .parser.js_parser import JSParser
from .parser.go_parser import GoParser
from .parser.php_parser import PHPParser

class Indexer:
    def __init__(self):
        self.symbols = [] # List of {name, type, file, line, language, role_hint}
        self.calls = []   # List of {caller, callee, file, line}
        self.parsers = {
            'python': PythonParser(),
            'javascript': JSParser(),
            'typescript': JSParser(),
            'go': GoParser(),
            'php': PHPParser()
        }
        self.noise_tokens = {
            'if', 'else', 'catch', 'for', 'while', 'switch', 'function', 
            'return', 'try', 'const', 'let', 'var', '$', 'async', 'await',
            'import', 'export', 'default', 'from', 'as', 'class', 'public',
            'private', 'protected', 'static', 'void', 'int', 'string', 'bool',
        }
        self._symbol_set = set() # For deduplication: (name, file, line)
        self._call_set = set()   # For deduplication: (caller, callee, file, line)
        self.apis = []           # List of {name, method, path, file, line}
        self.metrics = {}        # {file_path: {complexity, hotspots, risk}}

    def index_file(self, file_path, language):
        parser = self.parsers.get(language)
        if not parser:
            return

        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except Exception:
            return

        # Parse definitions
        defs = parser.parse_definitions(content, file_path)
        for d in defs:
            if d['name'] in self.noise_tokens:
                continue
            
            # Use tuple for set checking
            sym_key = (d['name'], d['file'], d['line'])
            if sym_key not in self._symbol_set:
                analysis = self._analyze_symbol(d['name'], content, d.get('complexity', 1))
                
                # Capture body
                start = d['line'] - 1
                end = d.get('end_line', d['line'])
                body = "\n".join(content.splitlines()[start:end])
                d['body'] = body
                
                # Structural Fingerprint (normalized hash)
                normalized_body = "".join(body.split()) # Remove all whitespace
                d['fingerprint'] = hashlib.sha256(normalized_body.encode()).hexdigest()

                d['role_hint'] = analysis['family']
                d['family'] = analysis['family']
                d['tags'] = analysis['tags']
                d['signals'] = list(set(analysis['signals'] + d.get('signals', [])))
                d['is_trivial'] = analysis['is_trivial']
                d['is_public'] = analysis.get('is_public', True)
                d['field_usage'] = d.get('field_usage', [])
                d['guards'] = d.get('guards', [])
                d['metadata'] = {
                    'is_auth_guard': analysis.get('is_auth_guard', False),
                    'is_destructive': analysis.get('is_destructive', False),
                    'is_data_mutation': analysis.get('is_data_mutation', False),
                    'is_read_only': analysis.get('is_read_only', True),
                    'is_financial': analysis.get('is_financial', False)
                }
                self.symbols.append(d)
                self._symbol_set.add(sym_key)
                
                # File-level metrics initialization
                if file_path not in self.metrics:
                    self.metrics[file_path] = {'complexity': 0, 'risk': 0, 'hotspots': 0}
                self.metrics[file_path]['complexity'] += d.get('complexity', 0)

        # Parse calls
        file_calls = parser.parse_calls(content, file_path)
        for c in file_calls:
            if c['callee'] in self.noise_tokens or c['caller'] in self.noise_tokens:
                continue
            
            call_key = (c['caller'], c['callee'], c['file'], c['line'])
            if call_key not in self._call_set:
                self.calls.append(c)
                self._call_set.add(call_key)

    def remove_file(self, file_path):
        """Remove all symbols and calls associated with a file."""
        self.symbols = [s for s in self.symbols if s['file'] != file_path]
        self.calls = [c for c in self.calls if c['file'] != file_path]
        self.apis = [a for a in self.apis if a['file'] != file_path]
        
        # Rebuild sets
        self._symbol_set = {(s['name'], s['file'], s['line']) for s in self.symbols}
        self._call_set = {(c['caller'], c['callee'], c['file'], c['line']) for c in self.calls}

    def _analyze_symbol(self, name, content, complexity):
        lower_name = name.lower()
        tags = []
        signals = []
        family = "utility" # default
        
        is_public = not name.startswith('_')
        is_auth_guard = False
        is_destructive = False
        is_data_mutation = False
        is_financial = False
        is_read_only = True # assumed until mutation detected

        # 1. Entrypoint detection
        if any(kw in lower_name for kw in ['route', 'handler', 'controller', 'api', 'endpoint']):
            family = "public-api"
            tags.append("entrypoint")
            is_public = True
        
        if any(kw in lower_name for kw in ['main', 'setup', 'init', 'bootstrap']):
            family = "infra"
            tags.append("startup-logic")
            is_public = True

        # 2. Security/Auth Boundary
        security_keywords = ['auth', 'login', 'permission', 'guard', 'secure', 'token', 'session', 'jwt', 'requireuser', 'requireadmin', 'checkrole']
        if any(kw in lower_name for kw in security_keywords) or (('user' in lower_name or 'admin' in lower_name) and any(p in lower_name for p in ['require', 'check', 'verify'])):
            family = "security"
            tags.append("auth-boundary")
            is_auth_guard = True
            is_public = True 

        # 3. Data Access / State Mutation
        mutation_keywords = ['save', 'update', 'delete', 'set', 'create', 'insert', 'drop', 'remove', 'write', 'upload', 'patch']
        if any(kw in lower_name for kw in mutation_keywords):
            family = "data-mutation"
            signals.append("state-mutation")
            is_data_mutation = True
            is_read_only = False
            
            destructive_keywords = ['delete', 'remove', 'drop', 'truncate', 'destroy', 'purge', 'clear']
            if any(kw in lower_name for kw in destructive_keywords):
                family = "destructive-action"
                is_destructive = True
                signals.append("data-deletion")
                tags.append("destructive")

        # 4. Financial / privileged logic
        financial_keywords = ['pay', 'bill', 'money', 'transaction', 'payout', 'tax', 'price', 'refund', 'checkout', 'pembayaran', 'tagihan']
        if any(kw in lower_name for kw in financial_keywords):
            is_financial = True
            tags.append("financial")
            if family == "utility": family = "critical-logic"
            
        if any(kw in lower_name for kw in ['admin', 'privileged', 'superuser', 'root']):
            tags.append("privileged")
            if family == "utility": family = "security" # Administrative logic is security

        # 5. IO / Shared Infrastructure
        if any(kw in lower_name for kw in ['read', 'load', 'fetch', 'get', 'file', 'db', 'query', 'request', 'json', 'xml']):
            if family == "utility": family = "io-infra"
            if "get" in lower_name or "read" in lower_name:
                is_read_only = True

        # 6. Formatting / Pure Helpers
        is_formatter = any(kw in lower_name for kw in ['format', 'parse', 'stringify', 'to_', 'convert', 'escape', 'sanitize', 'validate'])
        if is_formatter and family == "utility":
            family = "formatter"
            tags.append("pure-helper")

        # 7. Triviality
        # RULES:
        # - < 3 complexity is trivial
        # - BUT security/auth is NEVER trivial
        # - destructive is NEVER trivial
        # - financial is NEVER trivial
        is_trivial = False
        if complexity < 3:
            is_trivial = True
            if is_auth_guard or is_destructive or is_financial or family == "public-api":
                is_trivial = False
        
        if is_trivial:
            tags.append("trivial")
        
        return {
            'family': family,
            'tags': tags,
            'signals': signals,
            'is_trivial': is_trivial,
            'is_public': is_public,
            'is_auth_guard': is_auth_guard,
            'is_destructive': is_destructive,
            'is_data_mutation': is_data_mutation,
            'is_read_only': is_read_only,
            'is_financial': is_financial
        }

    def get_dead_code(self):
        """
        Identify symbols that are never called.
        """
        called_symbols = {c['callee'] for c in self.calls}
        dead_symbols = []
        for s in self.symbols:
            # Simple heuristic: if the name is not in called_symbols and it's not a class
            # (classes might be instantiated which we might not catch perfectly with regex)
            # This is a basic version.
            if s['name'] not in called_symbols and s['type'] in {'function', 'method'}:
                dead_symbols.append(s)
        return dead_symbols

    def save_to_json(self, path):
        data = {
            'symbols': self.symbols,
            'calls': self.calls,
            'apis': self.apis,
            'metrics': self.metrics
        }
        with open(path, 'w') as f:
            json.dump(data, f, indent=2)

    def load_from_json(self, path):
        if os.path.exists(path):
            with open(path, 'r') as f:
                data = json.load(f)
                self.symbols = data.get('symbols', [])
                self.calls = data.get('calls', [])
                self.apis = data.get('apis', [])
                self.metrics = data.get('metrics', {})
                # Rebuild sets for deduplication
                self._symbol_set = {(s['name'], s['file'], s['line']) for s in self.symbols}
                self._call_set = {(c['caller'], c['callee'], c['file'], c['line']) for c in self.calls}
