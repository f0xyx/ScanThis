import re
from .base_parser import BaseParser

class JSParser(BaseParser):
    def __init__(self):
        # Definitions: function name(), const name = () =>, class name
        self.def_patterns = [
            (r'function\s+([a-zA-Z0-9_$]+)\s*\(', 'function'),
            (r'const\s+([a-zA-Z0-9_$]+)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>', 'function'),
            (r'let\s+([a-zA-Z0-9_$]+)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>', 'function'),
            (r'var\s+([a-zA-Z0-9_$]+)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>', 'function'),
            (r'class\s+([a-zA-Z0-9_$]+)', 'class'),
            (r'([a-zA-Z0-9_$]+)\s*\([^)]*\)\s*\{', 'method'),
            # Routes: app.get('/path', ...)
            (r'app\.(get|post|put|delete|patch|use)\s*\(\s*[\'"]([^\'"]+)[\'"]', 'route'),
            # Events: el.addEventListener('click', ...) or onclick="..."
            (r'\.addEventListener\s*\(\s*[\'"]([^\'"]+)[\'"]', 'event'),
            (r'on(click|submit|change|input|keyup|keydown|load)\s*=', 'event'),
            # API Calls: fetch('/api/...') or axios.get('/api/...')
            (r'(?:fetch|axios(?:\.get|\.post|\.put|\.delete)?)\s*\(\s*[\'"]([^\'"]+)[\'"]', 'api_call'),
        ]
        # Calls: name(), obj.method(), obj.foo().bar()
        self.call_pattern = r'([a-zA-Z0-9_$]+)(?:\.([a-zA-Z0-9_$]+))*\s*\('

    def parse_definitions(self, content, file_path):
        definitions = []
        lines = content.splitlines()
        for i, line in enumerate(lines):
            for pattern, symbol_type in self.def_patterns:
                matches = re.finditer(pattern, line)
                for match in matches:
                    if symbol_type == 'route':
                        name = f"{match.group(1).upper()} {match.group(2)}"
                        # Basic middleware detection: look for symbols between path and handler
                        guards = self._extract_js_middleware(line)
                    elif symbol_type == 'event':
                        name = match.group(1)
                        guards = []
                    elif symbol_type == 'api_call':
                        name = match.group(0).split('(')[0].strip() + " " + match.group(1)
                        guards = []
                    else:
                        name = match.group(1)
                        guards = []
                    
                    # Extract signals (property access, field writes)
                    signals, field_usage = self._analyze_js_line(line, i + 1)

                    # Extract body
                    end_line = self._find_end_line(lines, i)
                    body = "\n".join(lines[i:end_line])

                    definitions.append({
                        'name': name,
                        'type': symbol_type,
                        'file': file_path,
                        'line': i + 1,
                        'end_line': end_line,
                        'language': 'javascript',
                        'parent': None,
                        'complexity': self._calculate_complexity(line),
                        'signals': signals,
                        'field_usage': field_usage,
                        'guards': guards,
                        'body': body
                    })
        return definitions

    def _extract_js_middleware(self, line):
        # Look for app.get('/path', guard1, guard2, handler)
        # Very heuristic: find words between comma and last comma
        parts = line.split(',')
        if len(parts) > 2:
            # Drop first (path) and last (handler)
            return [p.strip().split('(')[0] for p in parts[1:-1] if p.strip()]
        return []

    def _analyze_js_line(self, line, line_num):
        signals = []
        field_usage = []
        
        # Property access: obj.prop or obj["prop"]
        prop_matches = re.finditer(r'([a-zA-Z0-9_$]+)\.([a-zA-Z0-9_$]+)', line)
        for m in prop_matches:
            obj, prop = m.group(1), m.group(2)
            if obj not in {'console', 'res', 'req', 'window', 'document'}:
                field_usage.append({'field': prop, 'type': 'read', 'line': line_num})
                signals.append(f"read:{prop}")

        # Assignment: obj.prop = val or { prop: val }
        assign_matches = re.finditer(r'([a-zA-Z0-9_$]+)\.([a-zA-Z0-9_$]+)\s*=', line)
        for m in assign_matches:
            field_usage.append({'field': m.group(2), 'type': 'write', 'line': line_num})
            signals.append(f"write:{m.group(2)}")

        literal_matches = re.finditer(r'([a-zA-Z0-9_$]+)\s*:', line)
        for m in literal_matches:
            field_usage.append({'field': m.group(1), 'type': 'create', 'line': line_num})
            signals.append(f"create:{m.group(1)}")

        return list(set(signals)), field_usage

    def _find_end_line(self, lines, start_line_idx):
        """Heuristic to find the closing brace of a function/class."""
        brace_count = 0
        found_first = False
        
        for i in range(start_line_idx, len(lines)):
            line = lines[i]
            brace_count += line.count('{')
            brace_count -= line.count('}')
            
            if '{' in line:
                found_first = True
            
            if found_first and brace_count <= 0:
                return i + 1
        
        return start_line_idx + 1

    def _calculate_complexity(self, text):
        # Basic heuristic: branch count
        branches = ['if ', 'for ', 'while ', 'catch ', 'case ', ' && ', ' || ', '?.']
        count = 1
        for b in branches:
            count += text.count(b)
        return count

    def parse_calls(self, content, file_path):
        calls = []
        lines = content.splitlines()
        current_context = '<top-level>'
        
        # Very heuristic context tracking
        for i, line in enumerate(lines):
            # Try to update context if we find a function/method def
            for pattern, symbol_type in self.def_patterns:
                match = re.search(pattern, line)
                if match:
                    current_context = match.group(1)

            # Look for calls
            # This regex captures chained calls by looking for name( or .name(
            matches = re.finditer(r'([a-zA-Z0-9_$]+)\s*\(', line)
            for match in matches:
                callee = match.group(1)
                # Skip keywords that look like calls
                if callee in {'if', 'while', 'for', 'switch', 'catch', 'function', 'class'}:
                    continue
                    
                calls.append({
                    'caller': current_context,
                    'callee': callee,
                    'file': file_path,
                    'line': i + 1
                })
        return calls
