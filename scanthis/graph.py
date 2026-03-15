class GraphVisualizer:
    @staticmethod
    def to_ascii(tree, indent=''):
        result = indent + '+-- ' + tree['name'] + '\n'
        for i, child in enumerate(tree['children']):
            new_indent = indent + ('    ' if i == len(tree['children']) - 1 else '|   ')
            result += GraphVisualizer.to_ascii(child, new_indent)
        return result

    @staticmethod
    def print_dead_code(dead_symbols):
        if not dead_symbols:
            print("No dead code detected.")
            return
        
        print("Dead Code Detected:")
        for s in dead_symbols:
            print(f"- {s['name']} ({s['type']}) in {s['file']}:{s['line']}")
