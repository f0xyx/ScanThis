import ast
from .base_parser import BaseParser

class PythonParser(BaseParser):
    def parse_definitions(self, content, file_path):
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return []

        definitions = []
        
        class DefinitionVisitor(ast.NodeVisitor):
            def __init__(self, content):
                self.content = content
                self.scope = []
                self.definitions = []

            def visit_ClassDef(self, node):
                name = node.name
                parent = self.scope[-1] if self.scope else None
                body = ast.get_source_segment(self.content, node) or ""
                self.definitions.append({
                    'name': name,
                    'type': 'class',
                    'file': file_path,
                    'line': node.lineno,
                    'end_line': getattr(node, 'end_lineno', node.lineno),
                    'language': 'python',
                    'parent': parent,
                    'complexity': 1,
                    'signals': [],
                    'field_usage': self._get_class_fields(node),
                    'body': body
                })
                self.scope.append(name)
                self.generic_visit(node)
                self.scope.pop()

            def visit_FunctionDef(self, node):
                name = node.name
                parent = self.scope[-1] if self.scope else None
                symbol_type = 'function' if not parent else 'method'
                body = ast.get_source_segment(self.content, node) or ""
                
                # Check for routes and middleware
                route_info = self._get_route_info(node)
                middleware = self._get_middleware(node)
                
                if route_info:
                    self.definitions.append({
                        'name': route_info,
                        'type': 'route',
                        'file': file_path,
                        'line': node.lineno,
                        'language': 'python',
                        'parent': parent,
                        'guards': middleware,
                        'body': body
                    })

                # Extract signals from body (assignments, field access)
                signals, field_usage = self._analyze_body(node)

                self.definitions.append({
                    'name': name,
                    'type': symbol_type,
                    'file': file_path,
                    'line': node.lineno,
                    'end_line': getattr(node, 'end_lineno', node.lineno),
                    'language': 'python',
                    'parent': parent,
                    'complexity': self._calculate_complexity(node),
                    'signals': signals,
                    'field_usage': field_usage,
                    'guards': middleware,
                    'body': body
                })
                self.scope.append(name)
                self.generic_visit(node)
                self.scope.pop()

            def _get_class_fields(self, node):
                fields = []
                for n in node.body:
                    if isinstance(n, ast.Assign):
                        for target in n.targets:
                            if isinstance(target, ast.Name):
                                fields.append({'field': target.id, 'type': 'create', 'line': n.lineno})
                return fields

            def _analyze_body(self, node):
                signals = []
                field_usage = []
                for n in ast.walk(node):
                    if isinstance(n, ast.Assign):
                        for target in n.targets:
                            # self.status = 'paid'
                            if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == 'self':
                                field_usage.append({'field': target.attr, 'type': 'write', 'line': n.lineno})
                                signals.append(f"write:{target.attr}")
                            # status = 'paid'
                            elif isinstance(target, ast.Name):
                                field_usage.append({'field': target.id, 'type': 'write', 'line': n.lineno})
                    
                    if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load):
                        # val = self.status
                        if isinstance(n.value, ast.Name) and n.value.id == 'self':
                            field_usage.append({'field': n.attr, 'type': 'read', 'line': n.lineno})
                            signals.append(f"read:{n.attr}")
                return list(set(signals)), field_usage

            def _get_middleware(self, node):
                middleware = []
                for deco in node.decorator_list:
                    name = self._get_deco_name(deco.func if isinstance(deco, ast.Call) else deco)
                    if name and not any(kw in name.lower() for kw in ['get', 'post', 'put', 'delete', 'route']):
                        middleware.append(name)
                return middleware

            def _calculate_complexity(self, node):
                count = 1
                for n in ast.walk(node):
                    if isinstance(n, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.With, ast.BoolOp)):
                        count += 1
                return count

            def _get_route_info(self, node):
                for deco in node.decorator_list:
                    if isinstance(deco, ast.Call):
                        func_name = self._get_deco_name(deco.func)
                        if func_name and any(m in func_name for m in ['get', 'post', 'put', 'delete', 'route']):
                            # Try to get the path
                            if deco.args and isinstance(deco.args[0], ast.Constant):
                                return f"{func_name.split('.')[-1].upper()} {deco.args[0].value}"
                    elif isinstance(deco, ast.Attribute):
                        pass
                return None

            def _get_deco_name(self, node):
                if isinstance(node, ast.Name):
                    return node.id
                elif isinstance(node, ast.Attribute):
                    val = self._get_deco_name(node.value)
                    if val:
                        return f"{val}.{node.attr}"
                    return node.attr
                return None

            def visit_AsyncFunctionDef(self, node):
                self.visit_FunctionDef(node)

        visitor = DefinitionVisitor(content)
        visitor.visit(tree)
        return visitor.definitions

    def parse_calls(self, content, file_path):
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return []

        calls = []

        class CallVisitor(ast.NodeVisitor):
            def __init__(self):
                self.current_function = None
                self.calls = []

            def visit_FunctionDef(self, node):
                old_func = self.current_function
                self.current_function = node.name
                self.generic_visit(node)
                self.current_function = old_func

            def visit_AsyncFunctionDef(self, node):
                self.visit_FunctionDef(node)

            def visit_Call(self, node):
                callee = self._get_name(node.func)
                if callee:
                    self.calls.append({
                        'caller': self.current_function or '<top-level>',
                        'callee': callee,
                        'file': file_path,
                        'line': node.lineno
                    })
                self.generic_visit(node)

            def _get_name(self, node):
                if isinstance(node, ast.Name):
                    return node.id
                elif isinstance(node, ast.Attribute):
                    val = self._get_name(node.value)
                    if val:
                        return f"{val}.{node.attr}"
                    return node.attr
                return None

        visitor = CallVisitor()
        visitor.visit(tree)
        return visitor.calls
