import re
from .base_parser import BaseParser

class GoParser(BaseParser):
    def __init__(self):
        self.def_patterns = [
            (r'func\s+([a-zA-Z0-9_$]+)\s*\(', 'function'),
            (r'func\s*\([^)]+\)\s+([a-zA-Z0-9_$]+)\s*\(', 'method'),
            (r'type\s+([a-zA-Z0-9_$]+)\s+struct', 'class'),
        ]

    def parse_definitions(self, content, file_path):
        definitions = []
        lines = content.splitlines()
        for i, line in enumerate(lines):
            for pattern, symbol_type in self.def_patterns:
                match = re.search(pattern, line)
                if match:
                    signals, field_usage = self._analyze_go_line(line, i + 1)
                    # Extract body
                    end_line = self._find_end_line(lines, i)
                    body = "\n".join(lines[i:end_line])

                    definitions.append({
                        'name': match.group(1),
                        'type': symbol_type,
                        'file': file_path,
                        'line': i + 1,
                        'end_line': end_line,
                        'language': 'go',
                        'parent': None,
                        'signals': signals,
                        'field_usage': field_usage,
                        'guards': [],
                        'body': body
                    })
        return definitions

    def _analyze_go_line(self, line, line_num):
        signals = []
        field_usage = []
        # Property access: obj.Prop
        prop_matches = re.finditer(r'([a-zA-Z0-9_$]+)\.([A-Z][a-zA-Z0-9_$]*)', line)
        for m in prop_matches:
            field_usage.append({'field': m.group(2), 'type': 'read', 'line': line_num})
            signals.append(f"read:{m.group(2)}")
        # Assignment: obj.Prop = val or x := y
        assign_matches = re.finditer(r'([a-zA-Z0-9_$]+)\.([A-Z][a-zA-Z0-9_$]*)\s*=', line)
        for m in assign_matches:
            field_usage.append({'field': m.group(2), 'type': 'write', 'line': line_num})
            signals.append(f"write:{m.group(2)}")
        return list(set(signals)), field_usage

    def _find_end_line(self, lines, start_line_idx):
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

    def parse_calls(self, content, file_path):
        calls = []
        lines = content.splitlines()
        current_context = '<top-level>'
        for i, line in enumerate(lines):
            for pattern, _ in self.def_patterns:
                match = re.search(pattern, line)
                if match:
                    current_context = match.group(1)
            
            matches = re.finditer(r'([a-zA-Z0-9_$]+)\s*\(', line)
            for match in matches:
                callee = match.group(1)
                if callee in {'func', 'if', 'for', 'switch', 'select', 'chan', 'go', 'return'}:
                    continue
                calls.append({
                    'caller': current_context,
                    'callee': callee,
                    'file': file_path,
                    'line': i + 1
                })
        return calls
