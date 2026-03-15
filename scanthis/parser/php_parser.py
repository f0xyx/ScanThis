import re
from .base_parser import BaseParser

class PHPParser(BaseParser):
    def __init__(self):
        self.def_patterns = [
            (r'function\s+([a-zA-Z0-9_$]+)\s*\(', 'function'),
            (r'class\s+([a-zA-Z0-9_$]+)', 'class'),
            (r'public|protected|private\s+function\s+([a-zA-Z0-9_$]+)', 'method'),
        ]

    def parse_definitions(self, content, file_path):
        definitions = []
        lines = content.splitlines()
        for i, line in enumerate(lines):
            for pattern, symbol_type in self.def_patterns:
                match = re.search(pattern, line)
                if match:
                    # Extract body
                    end_line = self._find_end_line(lines, i)
                    body = "\n".join(lines[i:end_line])

                    definitions.append({
                        'name': match.group(1),
                        'type': symbol_type,
                        'file': file_path,
                        'line': i + 1,
                        'end_line': end_line,
                        'language': 'php',
                        'parent': None,
                        'body': body
                    })
        return definitions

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
            
            # Match function() or $obj->method()
            matches = re.finditer(r'(?:->|(?<![a-zA-Z0-9_$]))([a-zA-Z0-9_$]+)\s*\(', line)
            for match in matches:
                callee = match.group(1)
                if callee in {'if', 'for', 'foreach', 'while', 'switch', 'function', 'class', 'array'}:
                    continue
                calls.append({
                    'caller': current_context,
                    'callee': callee,
                    'file': file_path,
                    'line': i + 1
                })
        return calls
