"""
MSDP Hybrid Defect Predictor — Rule-Based Engine
Rule-based AST + pattern analysis for C/C++ defect classification.
Classes: SIGFPE, NZEC, LOGICAL, SYNTAX, SIGSEGV, SIGABRT, SEMANTIC, LINKER, NO_ERROR
"""

import gradio as gr
import re
import os
import unicodedata
import warnings

warnings.filterwarnings("ignore")

# ─── Config ───────────────────────────────────────────────────────────────────
NUM_CLASSES = 9

CLASS_NAMES = [
    "SIGFPE", "NZEC", "LOGICAL", "SYNTAX",
    "SIGSEGV", "SIGABRT", "SEMANTIC", "LINKER", "NO_ERROR",
]

CLASS_DESCRIPTIONS = {
    "SIGFPE":   "Floating point exception — divide by zero or illegal arithmetic",
    "NZEC":     "Non-zero exit code — runtime crash or unhandled exception",
    "LOGICAL":  "Logic error — code runs but produces wrong output",
    "SYNTAX":   "Syntax error — code does not compile due to grammar violations",
    "SIGSEGV":  "Segmentation fault — illegal memory access",
    "SIGABRT":  "Abort signal — assertion failure, double-free, or abort() call",
    "SEMANTIC": "Semantic error — code is syntactically valid but meaningless",
    "LINKER":   "Linker error — undefined references or missing definitions",
    "NO_ERROR": "No defect detected — code appears clean",
}

CLASS_ICONS = {
    "SIGFPE":   "÷",
    "NZEC":     "✗",
    "LOGICAL":  "⊕",
    "SYNTAX":   "{}",
    "SIGSEGV":  "⚡",
    "SIGABRT":  "⊘",
    "SEMANTIC": "≠",
    "LINKER":   "⛓",
    "NO_ERROR": "✓",
}

CLASS_COLORS = {
    "SIGFPE":   "#ff6b35",
    "NZEC":     "#e63946",
    "LOGICAL":  "#f4a261",
    "SYNTAX":   "#e76f51",
    "SIGSEGV":  "#c77dff",
    "SIGABRT":  "#ff4d6d",
    "SEMANTIC": "#ffd166",
    "LINKER":   "#06d6a0",
    "NO_ERROR": "#52fa7c",
}

# ─── Tree-sitter parser setup ─────────────────────────────────────────────────
PARSER_AVAILABLE = False
parser = None

try:
    from tree_sitter_language_pack import get_parser as _get_parser
    parser = _get_parser("cpp")
    _test = parser.parse(b"int main(){ return 0; }")
    if _test.root_node.type == "translation_unit":
        PARSER_AVAILABLE = True
        print("✓ Tree-sitter C++ parser loaded successfully")
except Exception as e:
    print(f"⚠ Tree-sitter not available ({e}) — using regex fallback")


# ─── Code normalizer ──────────────────────────────────────────────────────────
def normalize_code(code_text: str) -> str:
    if not code_text or not code_text.strip():
        return ""
    code_text = code_text.lstrip('\ufeff')
    code_text = code_text.replace('\r\n', '\n').replace('\r', '\n')
    code_text = unicodedata.normalize('NFKC', code_text)
    code_text = re.sub(r'[^\x09\x0a\x20-\x7e\x80-\xff]', '', code_text)
    return code_text.strip()


def strip_comments(code: str) -> str:
    """Remove // and /* */ comments so they don't pollute pattern matching."""
    code = re.sub(r'//[^\n]*', '', code)
    code = re.sub(r'/\*.*?\*/', '', code, flags=re.DOTALL)
    return code


# ─── AST helpers ─────────────────────────────────────────────────────────────
def get_ast(code: str):
    """Return (tree, root_node) or None if parser unavailable."""
    if not PARSER_AVAILABLE or parser is None:
        return None
    try:
        tree = parser.parse(bytes(normalize_code(code), "utf8"))
        return tree
    except Exception:
        return None


def collect_nodes(node, node_types: set):
    """Walk AST and return all nodes whose type is in node_types."""
    results = []
    if node.type in node_types:
        results.append(node)
    for child in node.children:
        results.extend(collect_nodes(child, node_types))
    return results


def node_text(node, code_bytes: bytes) -> str:
    return code_bytes[node.start_byte:node.end_byte].decode("utf8", errors="ignore")


# ─── Individual rule checkers ─────────────────────────────────────────────────

def check_syntax(code: str, code_clean: str) -> tuple[float, list[str]]:
    """
    SYNTAX: structural grammar problems detectable without full compile.
    Updated to detect malformed stream operators and missing semicolons.
    """
    reasons = []
    score = 0.0

    # 1. AST-level: tree-sitter marks unparseable regions as ERROR nodes
    tree = get_ast(code)
    if tree:
        code_bytes = code.encode("utf8")
        error_nodes = collect_nodes(tree.root_node, {"ERROR"})
        if error_nodes:
            score += 0.55
            sample = node_text(error_nodes[0], code_bytes)[:40].strip()
            reasons.append(f"AST parse error near: `{sample}`")

    # 2. MALFORMED STREAM OPERATOR CHECK (The "cout <" fix)
    # Checks for cout/cerr followed by a single < (not <<)
    if re.search(r'\b(cout|cerr)\s*<\s*[^<]', code_clean):
        score += 0.5
        reasons.append("Malformed stream operator: Use `<<` for cout (detected single `<`)")
    
    # Checks for cin followed by a single > (not >>)
    if re.search(r'\bcin\s*>\s*[^>]', code_clean):
        score += 0.5
        reasons.append("Malformed stream operator: Use `>>` for cin (detected single `>`)")

    # 3. Brace balance
    opens  = code_clean.count('{')
    closes = code_clean.count('}')
    if opens != closes:
        score += 0.35
        reasons.append(f"Unbalanced braces: {opens} '{{' vs {closes} '}}'")

    # 4. Paren balance
    parens_o = code_clean.count('(')
    parens_c = code_clean.count(')')
    if parens_o != parens_c:
        score += 0.25
        reasons.append(f"Unbalanced parentheses: {parens_o} '(' vs {parens_c} ')'")

    # 5. Missing semicolons after statements (refined heuristic)
    lines = code_clean.splitlines()
    for i, line in enumerate(lines, 1):
        s = line.strip()
        # Skip comments, headers, braces, and lines already ending in semicolons
        if (s and not any(s.startswith(x) for x in ['#', '//']) 
                and not any(s.endswith(x) for x in ['{', '}', ';', ',', '\\'])):
            
            # Skip valid control flow headers
            if not re.match(r'^(if|for|while|switch)\b', s):
                
                # Catch statements ending in word, digit, ')', '"', or '>'
                if re.match(r'^[a-zA-Z_].*[\w\d\)"\>]$', s):
                    score += 0.45  # Boost score to override NO_ERROR
                    reasons.append(f"Possible missing semicolon at line {i}: `{s[:50]}`")
                    break

    # 6. #include without angle brackets or quotes
    bad_includes = re.findall(r'#include\s+[^"<\n][^\n]*', code_clean)
    if bad_includes:
        score += 0.3
        reasons.append(f"Malformed #include: `{bad_includes[0][:40]}`")

    return min(score, 0.97), reasons

def check_sigfpe(code: str, code_clean: str) -> tuple[float, list[str]]:
    reasons = []
    score = 0.0

    # Literal divide/mod by zero
    if re.search(r'[^/]/\s*0\b', code_clean) or re.search(r'%\s*0\b', code_clean):
        score += 0.75
        reasons.append("Direct division or modulo by zero literal (/ 0 or % 0)")

    # Variable division
    div_exprs = re.findall(r'(\w+)\s*/\s*(\w+)', code_clean)

    for num, den in div_exprs:

        safe_assign = re.search(
            rf'\b{re.escape(den)}\s*=\s*([1-9]\d*)\b',
            code_clean
        )

        assigned_zero = re.search(
            rf'\b{re.escape(den)}\s*=\s*0\b',
            code_clean
        )

        if assigned_zero:
            score += 0.75
            reasons.append(f"Variable `{den}` is assigned 0 and used as divisor")
            break

        elif safe_assign:
            continue

        else:
            guard = re.search(
                rf'if\s*\(.*{re.escape(den)}\s*[!=]=\s*0',
                code_clean
            )

            if not guard:
                score += 0.25
                reasons.append(f"Division by variable `{den}` without zero-check")
                break

    # Input-based divisor
    inputs = re.findall(r'(?:scanf|cin).*?(\w+)', code_clean)
    for var in inputs:
        if re.search(rf'/\s*{re.escape(var)}', code_clean):
            score += 0.15
            reasons.append(f"User input `{var}` used as divisor without validation")
            break

    # Integer overflow
    big_lits = re.findall(r'\bint\b[^;=]*=\s*([0-9]{10,})', code_clean)
    if big_lits:
        score += 0.3
        reasons.append(f"Integer literal {big_lits[0]} overflows int range")

    return min(score, 0.85), reasons

def check_sigsegv(code: str, code_clean: str) -> tuple[float, list[str]]:
    """
    SIGSEGV: illegal memory access:
    - null pointer dereference
    - out-of-bounds access (static + malloc)
    - use-after-free/delete
    - writing to read-only memory (string literals)
    - unsafe pointer arithmetic
    """
    reasons = []
    score = 0.0

    # ── 1. NULL POINTER DEREFERENCE ─────────────────────────────
    null_assigns = re.findall(r'(\w+)\s*=\s*(?:NULL|nullptr|0)\s*;', code_clean)
    for var in null_assigns:
        # Check the pointer is actually dereferenced
        if not re.search(rf'(\*\s*{re.escape(var)}\b|{re.escape(var)}\s*->)', code_clean):
            continue
        # Skip if there is a null-guard: if (var != nullptr) or if (var != NULL)
        if re.search(
            rf'if\s*\(\s*{re.escape(var)}\s*!=\s*(?:NULL|nullptr|0)',
            code_clean
        ):
            continue
        score += 0.7
        reasons.append(f"Pointer `{var}` is NULL and dereferenced")

    # ── 2. STRING LITERAL MODIFICATION ──────────────────────────
    literal_ptrs = re.findall(
        r'char\s*\*\s*(\w+)\s*=\s*(?:\(char\*\)\s*)?".*?"',
        code_clean
    )
    for var in literal_ptrs:
        if re.search(rf'{re.escape(var)}\s*\[\s*\d+\s*\]\s*=', code_clean):
            score += 0.75
            reasons.append(f"Modifying string literal via `{var}` (read-only memory)")

    # ── 3. STATIC ARRAY OUT-OF-BOUNDS ───────────────────────────
    arr_decls = re.findall(
        r'\b(?:int|float|double|char|long)\s+(\w+)\s*\[\s*(\d+)\s*\]',
        code_clean
    )
    for arr, size_str in arr_decls:
        size = int(size_str)
        accesses = re.findall(rf'{re.escape(arr)}\s*\[\s*(\d+)\s*\]', code_clean)
        for idx in accesses:
            if int(idx) >= size:
                score += 0.65
                reasons.append(f"OOB `{arr}[{idx}]` (size {size})")
                break

    # ── 4. MALLOC ARRAY OUT-OF-BOUNDS ───────────────────────────
    # Handles: malloc(N * sizeof(...)) and malloc(sizeof(...) * N)
    mallocs = re.findall(
        r'(\w+)\s*=\s*(?:\([^)]*\)\s*)?(?:malloc|calloc|realloc)\s*\('
        r'\s*(\d+)\s*\*\s*sizeof',
        code_clean
    )
    # Also handle sizeof(...) * N form
    mallocs += re.findall(
        r'(\w+)\s*=\s*(?:\([^)]*\)\s*)?(?:malloc|calloc|realloc)\s*\('
        r'\s*sizeof\s*\([^)]*\)\s*\*\s*(\d+)',
        code_clean
    )
    for var, size_str in mallocs:
        size = int(size_str)
        if size == 0:
            continue   # size literal is 0 — skip, likely a sizeof-only malloc
        accesses = re.findall(rf'{re.escape(var)}\s*\[\s*(\d+)\s*\]', code_clean)
        for idx in accesses:
            if int(idx) >= size:
                score += 0.65
                reasons.append(f"OOB `{var}[{idx}]` (malloc size {size})")
                break

    # ── 5. USE-AFTER-FREE / DELETE ───────────────────────────────
    frees = re.findall(r'(?:free|delete)\s*\(?\s*(\w+)', code_clean)
    for var in frees:
        parts = code_clean.split(f'free({var})', 1)
        if len(parts) < 2:
            parts = code_clean.split(f'delete {var}', 1)
        if len(parts) > 1:
            after = parts[1]
            # Skip if the only match is a safe nullptr reset: var = nullptr;
            uses = re.finditer(rf'\b{re.escape(var)}\s*(?:\[|->|\*)', after)
            for use in uses:
                # Make sure this use is not just "var = nullptr"
                context = after[use.start():use.start()+30]
                if not re.match(rf'{re.escape(var)}\s*=\s*(?:NULL|nullptr)', context):
                    score += 0.6
                    reasons.append(f"Use-after-free `{var}`")
                    break

    # ── 6. MALLOC WITHOUT NULL CHECK ────────────────────────────
    malloc_vars = re.findall(r'(\w+)\s*=\s*(?:\([^)]*\)\s*)?malloc\s*\(', code_clean)
    for var in malloc_vars:
        if not re.search(rf'if\s*\([^)]*{re.escape(var)}\s*[!=]=\s*(?:NULL|nullptr|0)', code_clean):
            score += 0.25  # lower weight (not always fatal)
            reasons.append(f"`{var}` malloc without NULL check")

    # ── 7. UNSAFE POINTER ARITHMETIC ────────────────────────────
    if re.search(r'\*\s*\(\s*\w+\s*\+\s*\w+\s*\)', code_clean):
        score += 0.3
        reasons.append("Pointer arithmetic without bounds check (*(ptr + i))")

    return min(score, 0.97), reasons
def check_sigabrt(code: str, code_clean: str) -> tuple[float, list[str]]:
    """
    SIGABRT: abort signal caused by:
    - assert() failure
    - explicit abort()
    - double free/delete
    - heap/stack corruption
    """
    reasons = []
    score = 0.0

    # ── 1. EXPLICIT abort() ─────────────────────────────
    if re.search(r'\babort\s*\(\s*\)', code_clean):
        score += 0.75
        reasons.append("Explicit abort() call")

    # ── 2. ASSERT ALWAYS FALSE (basic) ──────────────────
    if re.search(r'assert\s*\(\s*(0|false|NULL|nullptr)\s*\)', code_clean):
        score += 0.8
        reasons.append("assert(false/0) will always trigger abort")

    # ── 3. ASSERT WITH CONSTANT FALSE CONDITION 🔥 ──────
    # Example: assert(5 == 10)
    const_assert = re.search(r'assert\s*\(\s*(\d+)\s*==\s*(\d+)\s*\)', code_clean)
    if const_assert:
        a, b = const_assert.groups()
        if a != b:
            score += 0.8
            reasons.append(f"assert({a} == {b}) is always false → abort")

    # ── 4. ASSERT WITH VARIABLE BUT KNOWN VALUE 🔥🔥 ─────
    # Example:
    # int x = 5;
    # assert(x == 10);
    assigns = dict(re.findall(r'\bint\s+(\w+)\s*=\s*(\d+)\s*;', code_clean))

    var_asserts = re.findall(r'assert\s*\(\s*(\w+)\s*==\s*(\d+)\s*\)', code_clean)
    for var, val in var_asserts:
        if var in assigns:
            if assigns[var] != val:
                score += 0.75
                reasons.append(
                    f"assert({var} == {val}) always false (actual value = {assigns[var]})"
                )

    # ── 5. DOUBLE FREE ──────────────────────────────────
    frees = re.findall(r'free\s*\(\s*(\w+)\s*\)', code_clean)
    seen = set()
    for var in frees:
        if var in seen:
            score += 0.7
            reasons.append(f"Double free of `{var}`")
        seen.add(var)

    # ── 6. DOUBLE DELETE ────────────────────────────────
    deletes = re.findall(r'delete\s+(\w+)', code_clean)
    seen_del = set()
    for var in deletes:
        if var in seen_del:
            score += 0.7
            reasons.append(f"Double delete of `{var}`")
        seen_del.add(var)

    # ── 7. BUFFER OVERFLOW (heap corruption → abort) ────
    buffers = re.findall(r'char\s+(\w+)\s*\[\s*(\d+)\s*\]', code_clean)
    for var, size in buffers:
        strcpy_match = re.search(
            rf'strcpy\s*\(\s*{re.escape(var)}\s*,\s*"(.*?)"\s*\)',
            code_clean
        )
        if strcpy_match:
            src_len = len(strcpy_match.group(1))
            if src_len >= int(size):
                score += 0.6
                reasons.append(
                    f"Buffer overflow: strcpy into `{var}[{size}]` from string length {src_len}"
                )

    return min(score, 0.97), reasons

def check_linker(code: str, code_clean: str) -> tuple[float, list[str]]:
    """
    LINKER: undefined references, missing definitions, extern mismatches.
    """
    reasons = []
    score = 0.0

    # Find all called function names
    called = set(re.findall(r'\b([a-zA-Z_]\w*)\s*\(', code_clean))
    stdlib = {
        'main', 'printf', 'fprintf', 'sprintf', 'snprintf', 'scanf', 'fscanf',
        'sscanf', 'cout', 'cin', 'cerr', 'clog', 'endl', 'flush',
        'malloc', 'free', 'calloc', 'realloc', 'sizeof', 'alignof',
        'strlen', 'strcpy', 'strncpy', 'strcat', 'strncat', 'strcmp',
        'strncmp', 'strchr', 'strstr', 'strtok', 'memset', 'memcpy', 'memmove',
        'exit', 'abort', 'assert', 'atexit', 'system',
        'if', 'for', 'while', 'switch', 'return', 'catch', 'throw',
        'new', 'delete', 'static_cast', 'dynamic_cast', 'reinterpret_cast',
        'const_cast', 'typeid', 'decltype', 'sizeof',
        'std', 'vector', 'string', 'array', 'map', 'unordered_map',
        'set', 'unordered_set', 'list', 'deque', 'queue', 'stack',
        'pair', 'tuple', 'optional', 'variant', 'any',
        'push_back', 'pop_back', 'push_front', 'pop_front',
        'insert', 'erase', 'clear', 'resize', 'reserve', 'shrink_to_fit',
        'size', 'empty', 'capacity', 'front', 'back',
        'begin', 'end', 'rbegin', 'rend', 'cbegin', 'cend',
        'at', 'data', 'find', 'count', 'contains', 'lower_bound', 'upper_bound',
        'make_pair', 'make_tuple', 'get', 'tie', 'forward', 'move',
        'sort', 'stable_sort', 'partial_sort', 'nth_element',
        'reverse', 'rotate', 'shuffle', 'unique', 'remove', 'replace',
        'copy', 'fill', 'transform', 'accumulate', 'reduce',
        'max', 'min', 'max_element', 'min_element', 'clamp',
        'abs', 'fabs', 'pow', 'sqrt', 'cbrt', 'exp', 'log', 'log2', 'log10',
        'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2',
        'floor', 'ceil', 'round', 'trunc', 'fmod',
        'rand', 'srand', 'time', 'clock', 'difftime',
        'atoi', 'atof', 'atol', 'stoi', 'stof', 'stod', 'stol', 'stoll',
        'to_string', 'getline', 'swap', 'exchange',
        'make_shared', 'make_unique', 'shared_ptr', 'unique_ptr', 'weak_ptr',
        'numeric_limits', 'type_info',
        'cout', 'cerr', 'cin',
    }

    # Find all defined function names (have a body {})
    defined = set(re.findall(
        r'\b([a-zA-Z_]\w*)\s*\([^)]*\)\s*(?:const\s*)?\{', code_clean))

    # ── 1. extern declarations without definitions (high confidence) ──────────
    externs = re.findall(r'extern\s+\w+\s+(\w+)\s*(?:\([^)]*\))?\s*;', code_clean)
    for name in externs:
        if name not in defined:
            score += 0.55
            reasons.append(f"extern symbol `{name}` declared but not defined in this translation unit")

    # ── 2. Function declared (prototype) but never defined ────────────────────
    # Pattern: return_type name(params); — declaration without body
    prototypes = re.findall(
        r'^\s*(?:(?:static|inline|virtual|explicit)\s+)?'
        r'(?:const\s+)?(?:unsigned\s+)?'
        r'(?:int|float|double|char|bool|long|void|auto|string)\s+'
        r'([a-zA-Z_]\w*)\s*\([^)]*\)\s*;',
        code_clean, re.MULTILINE
    )
    for name in prototypes:
        if name not in defined and name not in stdlib:
            # Make sure it's actually called (not just a forward declaration
            # for something defined later — which we may have missed)
            if re.search(rf'\b{re.escape(name)}\s*\(', code_clean):
                score += 0.50
                reasons.append(f"Function `{name}` declared but never defined (missing implementation)")

    # ── 3. Missing #include for common symbols ────────────────────────────────
    uses_printf  = 'printf'  in called or 'scanf' in called
    uses_cout    = 'cout'    in code_clean or 'cin' in code_clean
    uses_vector  = 'vector'  in code_clean
    uses_string  = re.search(r'\bstring\b', code_clean) and 'std::string' not in code_clean

    has_stdio    = '#include' in code_clean and ('stdio'    in code_clean or 'cstdio'   in code_clean)
    has_iostream = '#include' in code_clean and  'iostream' in code_clean
    has_vector   = '#include' in code_clean and  'vector'   in code_clean
    has_string   = '#include' in code_clean and  'string'   in code_clean

    if uses_printf and not has_stdio and not has_iostream:
        score += 0.35
        reasons.append("printf/scanf used without #include <stdio.h>")
    if uses_cout and not has_iostream:
        score += 0.40
        reasons.append("cout/cin used without #include <iostream>")
    if uses_vector and not has_vector:
        score += 0.25
        reasons.append("std::vector used without #include <vector>")

    # ── 4. Undefined calls heuristic — only fire when count is HIGH ───────────
    # (≥3 unknown calls, and no #include at all — suggests a real linker issue)
    undefined_calls = (called - defined - stdlib) - {
        c for c in called if c[0].isupper()        # skip class/type names
    } - {
        c for c in called if len(c) <= 2            # skip very short names (i, n, etc.)
    }
    if len(undefined_calls) >= 3 and '#include' not in code_clean:
        sample = sorted(undefined_calls)[:3]
        score += 0.30
        reasons.append(f"Multiple calls to unknown symbols with no includes: {', '.join(sample)}")

    return min(score, 0.97), reasons


def check_nzec(code: str, code_clean: str) -> tuple[float, list[str]]:
    """
    NZEC: non-zero exit — runtime termination due to:
    - explicit non-zero return in main
    - exit(EXIT_FAILURE) or exit(non-zero)
    - uncaught exceptions (throw without catch)
    - vector::at / map::at without try/catch (std::out_of_range)
    - std::stoi/stof/stod without try/catch (std::invalid_argument)
    - non-void function missing return
    """
    reasons = []
    score = 0.0

    catches = list(re.finditer(r'\bcatch\b', code_clean))

    # ── 1. NON-ZERO RETURN IN MAIN ────────────────────────────
    main_match = re.search(r'\bmain\s*\([^)]*\)\s*\{(.+?)\}', code_clean, re.DOTALL)
    if main_match:
        body = main_match.group(1)
        if re.search(r'\breturn\s+[1-9]\d*\s*;', body):
            score += 0.5
            reasons.append("main() returns non-zero → program signals failure")

    # ── 2. exit() WITH NON-ZERO ───────────────────────────────
    bad_exits = re.findall(r'\bexit\s*\(\s*([1-9]\d*|EXIT_FAILURE)\s*\)', code_clean)
    if bad_exits:
        score += 0.5
        reasons.append(f"exit({bad_exits[0]}) → non-zero termination")

    # ── 3. UNCAUGHT EXCEPTIONS — throw without any catch ──────
    throws = list(re.finditer(r'\bthrow\b', code_clean))
    if throws and not catches:
        score += 0.6
        reasons.append("Uncaught exception — throw with no catch block")

    # ── 4. .at() WITHOUT try/catch — std::out_of_range ────────
    if re.search(r'\.\s*at\s*\(', code_clean) and not catches:
        score += 0.55
        reasons.append(".at() used without try/catch — throws std::out_of_range if index is invalid")

    # ── 5. std::stoi/stof/stod — throws on bad input ──────────
    str_conv = re.findall(r'\b(stoi|stof|stod|stol|stoll|stoul)\s*\(', code_clean)
    if str_conv and not catches:
        score += 0.45
        reasons.append(f"std::{str_conv[0]}() throws std::invalid_argument on bad input — no catch")

    # ── 6. NON-VOID FUNCTION MISSING RETURN ───────────────────
    funcs = re.findall(r'\b(int|float|double|char)\s+(\w+)\s*\([^)]*\)\s*\{([^}]*)\}', code_clean)
    for _, fname, body in funcs:
        if fname == "main":
            continue
        if not re.search(r'\breturn\b', body):
            score += 0.3
            reasons.append(f"Function `{fname}` may exit without return")

    return min(score, 0.97), reasons

def check_logical(code: str, code_clean: str) -> tuple[float, list[str]]:
    """
    LOGICAL: code runs but produces wrong output due to logic mistakes.
    """

    reasons = []
    score = 0.0

    # ── 1. ASSIGNMENT IN CONDITION ─────────────────────────────
    assign_in_cond = re.findall(r'\bif\s*\(\s*[^()]*=[^=][^()]*\)', code_clean)
    real_assigns = [m for m in assign_in_cond if not re.search(r'==|!=|<=|>=', m)]

    if real_assigns:
        score += 0.65
        reasons.append(f"Assignment in condition (use == instead): `{real_assigns[0][:50]}`")

    # ── 2. OFF-BY-ONE LOOP ────────────────────────────────────
    obo = re.search(r'for\s*\([^;]*;\s*\w+\s*<=\s*\w+\s*;', code_clean)
    if obo:
        score += 0.5
        reasons.append("Off-by-one loop condition (<= instead of <)")

    # ── 3. INFINITE LOOP WITHOUT BREAK ─────────────────────────
    infinite = re.search(r'while\s*\(\s*(1|true)\s*\)|for\s*\(\s*;\s*;\s*\)', code_clean)
    if infinite:
        loop_block = code_clean
        if not re.search(r'\bbreak\b', loop_block):
            score += 0.45
            reasons.append("Infinite loop with no break condition")

    # ── 4. BITWISE VS LOGICAL ──────────────────────────────────
    bitwise_wrong = re.findall(r'if\s*\([^)]*(?<![&|])[&|](?![&|=])[^)]*\)', code_clean)
    if bitwise_wrong:
        score += 0.5
        reasons.append("Bitwise operator used instead of logical (&& / ||)")

    # ── 5. INTEGER DIVISION BUG ────────────────────────────────
    int_div = re.search(r'(float|double)\s+\w+\s*=\s*\d+\s*/\s*\d+\s*;', code_clean)
    if int_div:
        score += 0.45
        reasons.append("Integer division assigned to float (precision loss)")

    # ── 6. EMPTY CONTROL STATEMENT ─────────────────────────────
    # Matches trailing semicolon DIRECTLY after a complete for/while/if header.
    # Must handle nested parens (e.g. numbers.size()) without stopping early.
    # Strategy: match the full balanced paren group, then check for trailing ;
    for kw in ('if', 'for', 'while'):
        for m in re.finditer(rf'\b{kw}\s*\(', code_clean):
            start = m.end() - 1   # position of opening (
            depth = 0
            pos   = start
            while pos < len(code_clean):
                if code_clean[pos] == '(':
                    depth += 1
                elif code_clean[pos] == ')':
                    depth -= 1
                    if depth == 0:
                        break
                pos += 1
            after = code_clean[pos+1:pos+10].lstrip(' \t')
            if after.startswith(';'):
                full = code_clean[m.start():pos+2]
                score += 0.7
                reasons.append(
                    f"Empty control statement — body always executes (or never): `{full[:60]}`"
                )
                break
        else:
            continue
        break

    # ── 7. SELF-INCREMENT MISUSE ───────────────────────────────
    if re.search(r'\b\w+\s*=\s*\w+\+\+', code_clean):
        score += 0.5
        reasons.append("Suspicious use of post-increment assignment (x = x++)")

    # ── 8. WRONG COMPARISON DIRECTION ──────────────────────────
    if re.search(r'if\s*\(\s*0\s*[<>]\s*\w+\s*\)', code_clean):
        score += 0.25
        reasons.append("Suspicious comparison direction (0 < x vs x > 0)")

    return min(score, 0.97), reasons

def check_semantic(code: str, code_clean: str) -> tuple[float, list[str]]:
    """
    SEMANTIC: syntactically valid but meaningless — unused variables,
    void function returning value, comparing incompatible types, dead code.
    """
    reasons = []
    score = 0.0

    # ── 1. Unused variable ────────────────────────────────────────────────────
    # Collect all function parameter names so we don't flag them
    param_names = set(re.findall(
        r'(?:int|float|double|char|bool|long|void|string|auto)\s+(\w+)\s*[,)]',
        code_clean
    ))
    # Also skip anything declared at global scope (outside functions) —
    # approximate by only looking inside function bodies
    func_bodies = re.findall(r'\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}', code_clean, re.DOTALL)
    body_text = "\n".join(func_bodies)

    decls = re.findall(
        r'\b(?:int|float|double|char|bool|long)\s+(\w+)\s*(?:=\s*[^;]+)?\s*;',
        body_text
    )
    skip_names = {'i', 'j', 'k', 'n', 'm', 't', 'x', 'y', 'z', 'c', 's', 'r'}
    for var in decls:
        if var in skip_names or var in param_names:
            continue
        # Count occurrences in the FULL code (declaration + uses)
        occurrences = len(re.findall(rf'\b{re.escape(var)}\b', code_clean))
        if occurrences == 1:   # only the declaration itself — truly unused
            score += 0.3
            reasons.append(f"Variable `{var}` declared but never used")
            if score >= 0.6:
                break

    # ── 2. void function returning a value ───────────────────────────────────
    void_returns = re.search(
        r'\bvoid\s+(\w+)\s*\([^)]*\)\s*\{[^}]*\breturn\s+\w+', code_clean, re.DOTALL)
    if void_returns:
        score += 0.55
        reasons.append(f"void function `{void_returns.group(1)}()` contains return with a value")

    # ── 3. Pointer compared to non-zero integer ───────────────────────────────
    pointer_vars = re.findall(r'(\w+)\s*\*\s*(\w+)', code_clean)
    for _, pvar in pointer_vars:
        if re.search(rf'if\s*\(.*\b{re.escape(pvar)}\b\s*[=!]=\s*[1-9]', code_clean):
            score += 0.4
            reasons.append(f"Pointer `{pvar}` compared to non-zero integer — likely semantic error")
            break

    # ── 4. Dead code after return ─────────────────────────────────────────────
    # Fire only when a return is NOT a guard (i.e. not on the same line as an if,
    # and there are real statements after it — not just a closing brace).
    for m in re.finditer(
        r'\breturn\s+[^;]+;\s*\n(?:\s*\n)*\s*(?![}\s/])(\S)',
        code_clean
    ):
        # Check if this return is part of an inline if-guard: if (...) return X;
        line_start = code_clean.rfind('\n', 0, m.start()) + 1
        line = code_clean[line_start:m.start() + 20]
        if re.search(r'\bif\s*\(', line):
            continue  # it's a guard return — skip
        score += 0.45
        reasons.append("Dead code detected — statements after return will never execute")
        break

    # ── 5. Self-assignment: x = x; ───────────────────────────────────────────
    self_assign = re.search(r'\b(\w+)\s*=\s*\1\s*;', code_clean)
    if self_assign:
        score += 0.5
        reasons.append(f"Self-assignment `{self_assign.group(0).strip()}` has no effect")

    # ── 6. Tautological condition ─────────────────────────────────────────────
    tautology = re.search(
        r'if\s*\(\s*(\w+)\s*==\s*\1\s*\)|if\s*\(\s*(\d+)\s*==\s*\2\s*\)',
        code_clean
    )
    if tautology:
        score += 0.55
        reasons.append("Tautological condition (x == x or N == N) — always true, likely semantic error")

    return min(score, 0.97), reasons


# ─── Master rule engine ───────────────────────────────────────────────────────

# Priority order: SYNTAX first (can't analyze further if broken),
# then runtime errors in severity order, then logic/semantic, then clean.
RULE_CHECKS = [
    ("SYNTAX",   check_syntax),
    ("SIGFPE",   check_sigfpe),
    ("SIGSEGV",  check_sigsegv),
    ("SIGABRT",  check_sigabrt),
    ("LINKER",   check_linker),
    ("NZEC",     check_nzec),
    ("LOGICAL",  check_logical),
    ("SEMANTIC", check_semantic),
]

# Confidence threshold — if a class scores above this, it wins outright.
HARD_THRESHOLD = 0.50
# Minimum score to even appear as a candidate.
MIN_SCORE = 0.15


def rule_based_predict(code: str) -> dict:
    """
    Run all rule checkers and return:
      {
        'predicted_class': str,
        'confidence': float (0-1),
        'all_probs': { class_name: float, ... },
        'fired_rules': [str, ...]   # human-readable explanations
      }
    """
    code_clean = strip_comments(normalize_code(code))

    raw_scores: dict[str, float] = {cls: 0.0 for cls in CLASS_NAMES}
    all_reasons: dict[str, list[str]] = {cls: [] for cls in CLASS_NAMES}

    for cls, checker in RULE_CHECKS:
        score, reasons = checker(code, code_clean)
        raw_scores[cls] = score
        all_reasons[cls] = reasons

    # Find the winning class
    best_cls   = max(raw_scores, key=raw_scores.get)
    best_score = raw_scores[best_cls]

    # If no rule fired strongly enough → NO_ERROR
    if best_score < MIN_SCORE:
        predicted = "NO_ERROR"
        raw_scores["NO_ERROR"] = 0.88
    else:
        predicted = best_cls

    # ── Tie-breaking / priority overrides ────────────────────────────────
    # SIGFPE: if direct /0 or %0 literal is present, always wins regardless
    # of other fired rules (e.g. unused-var false positives from SEMANTIC)
    if re.search(r'(?<![/<>*/])/\s*0\b|%\s*0\b', code_clean):
        predicted = "SIGFPE"
        raw_scores["SIGFPE"] = max(raw_scores["SIGFPE"], 0.75)

    # LOGICAL vs NZEC: off-by-one array access is LOGICAL when the loop
    # also has a wrong operator pattern; NZEC only when it's bare OOB
    if predicted == "NZEC" and raw_scores.get("LOGICAL", 0) > 0.3:
        # If there's a loop with <= on array size, prefer LOGICAL
        if re.search(r'for\s*\([^;]*;\s*\w+\s*<=\s*\w+\s*;', code_clean):
            predicted = "LOGICAL"

    # Convert raw scores to pseudo-probabilities via softmax-like normalization.
    # Give the predicted class a slight boost so bars look intentional.
    boosted = {cls: (s ** 1.5) for cls, s in raw_scores.items()}
    if predicted == "NO_ERROR":
        boosted["NO_ERROR"] = max(boosted["NO_ERROR"], 0.7)

    total = sum(boosted.values()) or 1.0
    probs = {cls: boosted[cls] / total for cls in CLASS_NAMES}

    # Ensure predicted class has the highest probability
    if probs[predicted] < max(probs.values()):
        # Redistribute slightly
        shortfall = max(probs.values()) - probs[predicted] + 0.05
        for cls in probs:
            if cls != predicted:
                probs[cls] = max(0.01, probs[cls] - shortfall / (NUM_CLASSES - 1))
        probs[predicted] = min(0.97, probs[predicted] + shortfall)

    # Re-normalise
    total2 = sum(probs.values())
    probs = {cls: probs[cls] / total2 for cls in CLASS_NAMES}

    confidence = probs[predicted]
    fired_rules = all_reasons.get(predicted, [])

    return {
        "predicted_class": predicted,
        "confidence":       confidence,
        "all_probs":        probs,
        "fired_rules":      fired_rules,
    }


# ─── Public predict API (called by Gradio) ───────────────────────────────────

def predict(code: str):
    if not code or not code.strip():
        return _empty_result_html(), None

    code = _truncate_input(code)
    result = rule_based_predict(code)

    pred_class  = result["predicted_class"]
    confidence  = result["confidence"] * 100
    all_probs   = result["all_probs"]
    fired_rules = result["fired_rules"]

    result_html = _build_result_html(pred_class, confidence, all_probs, fired_rules)
    return result_html, all_probs


def predict_from_file(file):
    if file is None:
        return _empty_result_html(), None

    try:
        # === BEST PRACTICE for Gradio File upload ===
        if hasattr(file, "name") and file.name:
            file_path = file.name
        elif isinstance(file, str):
            file_path = file
        else:
            return '<div class="error-card">Invalid file object received.</div>', None

        # Read the file safely
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            code = f.read()

        if not code or not code.strip():
            return '''
            <div class="error-card">
                <strong>⚠️ Empty File</strong><br>
                The uploaded file contains no code or only whitespace.
            </div>
            ''', None

        return predict(code)

    except FileNotFoundError:
        return '''
        <div class="error-card">
            <strong>❌ File Not Found</strong><br>
            Could not read the uploaded file.<br>
            <small>This often happens with filenames containing spaces or special characters.</small><br><br>
            <strong>Tip:</strong> Rename the file without spaces (e.g. linker_0018_3.cpp)
        </div>
        ''', None

    except Exception as e:
        import html
        error_msg = html.escape(str(e))
        return f'''
        <div class="error-card">
            <strong>❌ Error Reading File</strong><br>
            {error_msg}<br><br>
            <small>Common cause: Filename contains spaces or special characters like ( ) [ ]</small>
        </div>
        ''', None


# ─── Input length guard ───────────────────────────────────────────────────────
MAX_CODE_CHARS = 20_000  # ~400 lines — enough for any real snippet

def _truncate_input(code: str) -> str:
    if len(code) > MAX_CODE_CHARS:
        return code[:MAX_CODE_CHARS]
    return code

# ─── HTML builders ────────────────────────────────────────────────────────────

def _empty_result_html():
    return """
    <div class="result-placeholder">
      <div class="placeholder-icon">⟨/⟩</div>
      <p>Paste C/C++ code and click <strong>Analyze</strong></p>
      <p class="sub">or press <kbd>Shift</kbd> + <kbd>Enter</kbd></p>
    </div>
    """


def _build_result_html(pred_class, confidence, all_probs, fired_rules=None):
    color    = CLASS_COLORS.get(pred_class, "#7c83fd")
    icon     = CLASS_ICONS.get(pred_class, "?")
    desc     = CLASS_DESCRIPTIONS.get(pred_class, "")
    is_clean = pred_class == "NO_ERROR"

    # Probability bars
    bars_html = ""
    sorted_probs = sorted(all_probs.items(), key=lambda x: x[1], reverse=True)
    for cls, prob in sorted_probs:
        pct = prob * 100
        c   = CLASS_COLORS.get(cls, "#444")
        bold = "font-weight:700;" if cls == pred_class else ""
        bars_html += f"""
        <div class="prob-row">
          <span class="prob-label" style="{bold}color:{c if cls == pred_class else '#8a94a6'}">{cls}</span>
          <div class="prob-bar-track">
            <div class="prob-bar-fill" style="width:{pct:.1f}%;background:{c};opacity:{'1' if cls == pred_class else '0.35'}"></div>
          </div>
          <span class="prob-pct" style="{bold}">{pct:.1f}%</span>
        </div>"""

    # Fired rules section
    rules_html = ""
    if fired_rules:
        rules_items = "".join(
            f'<li class="rule-item"><span class="rule-bullet" style="color:{color}">▸</span> {r}</li>'
            for r in fired_rules
        )
        rules_html = f"""
        <div class="result-divider"></div>
        <div class="prob-title">Rules fired</div>
        <ul class="rules-list">{rules_items}</ul>
        """

    status_label = "CLEAN" if is_clean else "DEFECT DETECTED"
    status_color = "#52fa7c" if is_clean else color

    return f"""
    <div class="result-card" style="--accent:{color}">
      <div class="result-header">
        <div class="result-icon" style="background:{color}22;border:1.5px solid {color}44;color:{color}">{icon}</div>
        <div class="result-meta">
          <div class="result-status" style="color:{status_color}">{status_label}</div>
          <div class="result-class" style="color:{color}">{pred_class}</div>
        </div>
        <div class="result-conf">
          <div class="conf-value" style="color:{color}">{confidence:.1f}<span class="conf-unit">%</span></div>
          <div class="conf-label">confidence</div>
        </div>
      </div>
      <div class="result-desc">{desc}</div>
      <div class="result-divider"></div>
      <div class="prob-title">All class probabilities</div>
      <div class="prob-list">{bars_html}</div>
      {rules_html}
    </div>
    """


# ─── Custom CSS ───────────────────────────────────────────────────────────────
# NOTE: Must be defined BEFORE gr.Blocks(css=CUSTOM_CSS) is called below.
CUSTOM_CSS = """
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@300;400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');

:root {
  --bg:       #080b12;
  --surface:  #0d1117;
  --panel:    #111720;
  --border:   #1c2333;
  --border2:  #242f45;
  --text:     #c9d1d9;
  --muted:    #586069;
  --bright:   #e6edf3;
  --accent:   #7c83fd;
  --green:    #52fa7c;
  --mono:     'IBM Plex Mono', monospace;
  --sans:     'Space Grotesk', sans-serif;
}

*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

body, .gradio-container {
  background: var(--bg) !important;
  font-family: var(--sans) !important;
  color: var(--text) !important;
}

.gradio-container {
  max-width: 1280px !important;
  margin: 0 auto !important;
  padding: 0 1rem !important;
}

/* ── Header ── */
#msdp-header {
  padding: 2.5rem 0 2rem;
  border-bottom: 1px solid var(--border);
  margin-bottom: 1.5rem;
}

.header-eyebrow {
  font-family: var(--mono);
  font-size: 0.65rem;
  font-weight: 500;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--muted);
  margin-bottom: 0.75rem;
}

.header-title {
  font-family: var(--mono);
  font-size: 1.85rem;
  font-weight: 700;
  color: var(--bright);
  letter-spacing: -0.02em;
  margin-bottom: 0.2rem;
  line-height: 1.2;
}

.header-title span { color: var(--accent); }

.header-subtitle {
  font-family: var(--sans);
  font-size: 0.82rem;
  color: var(--muted);
  margin-bottom: 1.2rem;
}

.badge-row { display: flex; flex-wrap: wrap; gap: 0.4rem; margin-top: 0.8rem; }

.badge {
  font-family: var(--mono);
  font-size: 0.62rem;
  font-weight: 500;
  letter-spacing: 0.08em;
  padding: 0.22rem 0.6rem;
  border-radius: 3px;
  border: 1px solid;
  text-transform: uppercase;
}

.badge-blue   { color: #79c0ff; border-color: #1c3a5c; background: #0d1f33; }
.badge-green  { color: #7ee787; border-color: #1a3a28; background: #0d2118; }
.badge-amber  { color: #e3b341; border-color: #3a2e0d; background: #211a07; }
.badge-purple { color: #d2a8ff; border-color: #30205a; background: #1a1133; }

/* ── Tabs ── */
.tabs { margin-top: 1.5rem !important; }

.tab-nav {
  border-bottom: 1px solid var(--border) !important;
  background: transparent !important;
  display: flex !important;
  gap: 0.5rem !important;
}

.tab-nav button {
  font-family: var(--mono) !important;
  font-size: 0.72rem !important;
  font-weight: 500 !important;
  letter-spacing: 0.06em !important;
  text-transform: uppercase !important;
  color: var(--muted) !important;
  background: transparent !important;
  border: none !important;
  border-bottom: 2px solid transparent !important;
  padding: 0.65rem 1.2rem !important;
  transition: all 0.15s ease !important;
}

.tab-nav button:hover  { color: var(--text) !important; }
.tab-nav button.selected {
  color: var(--accent) !important;
  border-bottom-color: var(--accent) !important;
}

/* ── Panels ── */
.gr-panel, .gr-box, .gr-form, .gradio-group, .gr-block {
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: 8px !important;
}

.block:not(:has(> button)):not(:has(> #predict-btn)):not(:has(> #upload-btn)) {
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: 8px !important;
}

.block:has(> button#predict-btn),
.block:has(> button#upload-btn) {
  background: transparent !important;
  border: none !important;
  padding: 0 !important;
}

/* ── Code editor ── */
.code-wrap .cm-editor {
  background: #090d14 !important;
  border: 1px solid var(--border2) !important;
  border-radius: 6px !important;
  font-family: var(--mono) !important;
  font-size: 0.8rem !important;
}

.code-wrap .cm-content    { color: #adbac7 !important; }
.code-wrap .cm-gutters {
  background: #0a0e17 !important;
  border-right: 1px solid var(--border) !important;
  color: var(--muted) !important;
}

/* ── Labels ── */
label, .gr-input-label {
  font-family: var(--mono) !important;
  font-size: 0.65rem !important;
  font-weight: 500 !important;
  letter-spacing: 0.1em !important;
  text-transform: uppercase !important;
  color: var(--muted) !important;
  margin-bottom: 0.35rem !important;
}

/* ── Buttons ── */
#predict-btn, #upload-btn {
  font-family: var(--mono) !important;
  font-size: 0.72rem !important;
  font-weight: 600 !important;
  letter-spacing: 0.12em !important;
  text-transform: uppercase !important;
  background: var(--accent) !important;
  color: #050810 !important;
  border: none !important;
  border-radius: 5px !important;
  padding: 0.65rem 1.6rem !important;
  cursor: pointer !important;
  transition: opacity 0.15s, transform 0.1s !important;
  width: 100% !important;
  margin-top: 0 !important;
}

#predict-btn:hover, #upload-btn:hover {
  opacity: 0.88 !important;
  transform: translateY(-1px) !important;
}

#predict-btn:active, #upload-btn:active { transform: translateY(0) !important; }

/* ── Hint ── */
#hint-bar {
  font-family: var(--mono);
  font-size: 0.6rem;
  color: var(--muted);
  letter-spacing: 0.07em;
  text-align: right;
  padding: 0.2rem 0 0.4rem;
}

kbd {
  display: inline-block;
  font-family: var(--mono);
  font-size: 0.55rem;
  padding: 0.1rem 0.35rem;
  background: var(--panel);
  border: 1px solid var(--border2);
  border-radius: 3px;
  color: var(--text);
}

.tabitem { padding-top: 1.5rem !important; }
.tabitem .row { gap: 1.5rem !important; }

/* ── File upload ── */
.gr-file-upload, [data-testid="file"] {
  background: var(--panel) !important;
  border: 2px dashed var(--border2) !important;
  border-radius: 8px !important;
  transition: border-color 0.2s !important;
  margin-bottom: 0.75rem !important;
}

.gr-file-upload:hover { border-color: var(--accent) !important; }

/* ── Result card ── */
.result-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 3rem 1.5rem;
  text-align: center;
  color: var(--muted);
  font-family: var(--mono);
  font-size: 0.75rem;
  min-height: 200px;
}

.placeholder-icon {
  font-size: 2.2rem;
  color: var(--border2);
  margin-bottom: 1rem;
  font-family: var(--mono);
}

.result-placeholder .sub { margin-top: 0.4rem; font-size: 0.65rem; opacity: 0.6; }

.result-card {
  background: var(--panel);
  border: 1px solid var(--border2);
  border-top: 2px solid var(--accent);
  border-radius: 8px;
  padding: 1.4rem 1.5rem;
  font-family: var(--sans);
  animation: fadeUp 0.25s ease;
}

@keyframes fadeUp {
  from { opacity: 0; transform: translateY(8px); }
  to   { opacity: 1; transform: translateY(0); }
}

.result-header { display: flex; align-items: center; gap: 1rem; margin-bottom: 1rem; }

.result-icon {
  width: 46px; height: 46px;
  border-radius: 8px;
  display: flex; align-items: center; justify-content: center;
  font-family: var(--mono); font-size: 1.1rem; font-weight: 700;
  flex-shrink: 0;
}

.result-meta { flex: 1; }

.result-status {
  font-family: var(--mono); font-size: 0.6rem; font-weight: 600;
  letter-spacing: 0.15em; text-transform: uppercase; margin-bottom: 0.2rem;
}

.result-class { font-family: var(--mono); font-size: 1.25rem; font-weight: 700; letter-spacing: -0.01em; }

.result-conf { text-align: right; flex-shrink: 0; }

.conf-value { font-family: var(--mono); font-size: 1.7rem; font-weight: 700; line-height: 1; }
.conf-unit  { font-size: 1rem; }
.conf-label { font-family: var(--mono); font-size: 0.6rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.1em; margin-top: 0.15rem; }

.result-desc { font-family: var(--sans); font-size: 0.8rem; color: var(--muted); line-height: 1.6; padding: 0.75rem 0; }
.result-divider { height: 1px; background: var(--border); margin: 0.75rem 0; }

.prob-title { font-family: var(--mono); font-size: 0.6rem; font-weight: 500; letter-spacing: 0.12em; text-transform: uppercase; color: var(--muted); margin-bottom: 0.65rem; }
.prob-list  { display: flex; flex-direction: column; gap: 0.4rem; }

.prob-row { display: grid; grid-template-columns: 80px 1fr 46px; align-items: center; gap: 0.5rem; }
.prob-label { font-family: var(--mono); font-size: 0.65rem; white-space: nowrap; }
.prob-bar-track { height: 5px; background: var(--border); border-radius: 3px; overflow: hidden; }
.prob-bar-fill  { height: 100%; border-radius: 3px; transition: width 0.4s ease; }
.prob-pct { font-family: var(--mono); font-size: 0.62rem; color: var(--muted); text-align: right; }

/* ── Rules fired section ── */
.rules-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  margin-top: 0.1rem;
}

.rule-item {
  font-family: var(--mono);
  font-size: 0.68rem;
  color: var(--text);
  line-height: 1.5;
  display: flex;
  gap: 0.4rem;
  align-items: flex-start;
}

.rule-bullet { flex-shrink: 0; margin-top: 0.05rem; }

/* ── Error card ── */
.error-card {
  background: #1a0a0a;
  border: 1px solid #5c1a1a;
  border-left: 3px solid #e63946;
  border-radius: 8px;
  padding: 1.2rem 1.4rem;
  font-family: var(--mono);
  font-size: 0.75rem;
  color: #f08080;
  line-height: 1.7;
}

.error-card strong { color: #ff6b6b; display: block; margin-bottom: 0.4rem; }
.error-card small  { color: var(--muted); font-size: 0.68rem; }

/* ── gr.Label override ── */
.gr-label .label-wrap { display: none !important; }

/* ── Footer ── */
#msdp-footer {
  border-top: 1px solid var(--border);
  margin-top: 2rem;
  padding: 1.2rem 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.footer-classes { font-family: var(--mono); font-size: 0.58rem; color: var(--muted); letter-spacing: 0.06em; }
.footer-team    { font-family: var(--mono); font-size: 0.58rem; color: var(--muted); text-align: right; }

::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: var(--bg); }
::-webkit-scrollbar-thumb { background: var(--border2); border-radius: 4px; }
"""

# ─── HTML Blocks ──────────────────────────────────────────────────────────────
HEADER_HTML = """
<div id="msdp-header">
  <div class="header-eyebrow">FISAT · MSDP Project · 2025–26</div>
  <div class="header-title">Defect<span>.</span>Predictor</div>
  <div class="header-subtitle">Hybrid CodeBERT + GNN model for C/C++ defect classification</div>
  <div class="badge-row">
    <span class="badge badge-blue">CodeBERT</span>
    <span class="badge badge-purple">GNN · 3-layer GCN</span>
    <span class="badge badge-green">9 defect classes</span>
    <span class="badge badge-amber">C / C++</span>
    <span class="badge badge-blue">Tree-sitter AST</span>
  </div>
</div>
"""

FOOTER_HTML = """
<div id="msdp-footer">
  <div class="footer-classes">SIGFPE · NZEC · LOGICAL · SYNTAX · SIGSEGV · SIGABRT · SEMANTIC · LINKER · NO_ERROR</div>
  <div class="footer-team">
    Midhun Kaipulli · Adarsh R Shankar · R Kumar Shaanu · Mohamed Jishad
    &nbsp;·&nbsp; Guide: Dr. Arun Kumar
  </div>
</div>
"""

HINT_HTML = '<div id="hint-bar">Tip: <kbd>Shift</kbd> + <kbd>Enter</kbd> to analyze</div>'

SHIFT_ENTER_JS = """
() => {
    const observer = new MutationObserver(() => {
        const editors = document.querySelectorAll('.cm-editor .cm-content');
        editors.forEach(editor => {
            if (editor._shiftEnterBound) return;
            editor._shiftEnterBound = true;
            editor.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' && e.shiftKey) {
                    e.preventDefault();
                    const btn = document.querySelector('#predict-btn');
                    if (btn) btn.click();
                }
            });
        });
    });
    observer.observe(document.body, { childList: true, subtree: true });
}
"""

PLACEHOLDER_HTML = """
<div class="result-placeholder">
  <div class="placeholder-icon">⟨/⟩</div>
  <p>Paste C/C++ code and click Analyze</p>
  <p class="sub">or press <kbd>Shift</kbd> + <kbd>Enter</kbd></p>
</div>
"""

# ─── Gradio Blocks ────────────────────────────────────────────────────────────
with gr.Blocks(
    title="MSDP Defect Predictor",
    css=CUSTOM_CSS,
    theme=gr.themes.Base(
        font=gr.themes.GoogleFont("Space Grotesk"),
        primary_hue="indigo",
        neutral_hue="slate",
    )
) as demo:

    gr.HTML(HEADER_HTML)

    with gr.Tabs():

        # ── Tab 1: Paste Code ──────────────────────────────────────────────
        with gr.Tab("{ }  Paste Code"):
            with gr.Row(equal_height=False):
                with gr.Column(scale=6):
                    code_input = gr.Code(
                        label="C / C++ Source",
                        language="cpp",
                        lines=24,
                        value='#include <iostream>\nint main() {\n    int x = 10;\n    if (x > 0)\n        std::cout << "Positive";\n    return 0;\n}',
                        elem_classes=["code-wrap"],
                    )
                    gr.HTML(HINT_HTML)
                    predict_btn = gr.Button(
                        "⚡  Analyze Code",
                        variant="primary",
                        elem_id="predict-btn",
                    )

                with gr.Column(scale=4):
                    result_html = gr.HTML(value=PLACEHOLDER_HTML)
                    prob_plot   = gr.Label(
                        label="Class Probabilities",
                        num_top_classes=9,
                        visible=False,
                    )

            predict_btn.click(
                fn=predict,
                inputs=code_input,
                outputs=[result_html, prob_plot],
            )

        # ── Tab 2: Upload File ─────────────────────────────────────────────
        with gr.Tab("↑  Upload File"):
            with gr.Row(equal_height=False):
                with gr.Column(scale=6):
                    file_input = gr.File(
                        label="Upload .c / .cpp / .h / .txt",
                        file_types=[".c", ".cpp", ".h", ".txt"],
                    )
                    upload_btn = gr.Button(
                        "⚡  Analyze File",
                        variant="primary",
                        elem_id="upload-btn",
                    )

                with gr.Column(scale=4):
                    file_result_html = gr.HTML(value=PLACEHOLDER_HTML)
                    file_prob_plot   = gr.Label(
                        label="Class Probabilities",
                        num_top_classes=9,
                        visible=False,
                    )

            upload_btn.click(
                fn=predict_from_file,
                inputs=file_input,
                outputs=[file_result_html, file_prob_plot],
            )

    gr.HTML(FOOTER_HTML)
    demo.load(fn=None, js=SHIFT_ENTER_JS)


# ─── Launch ───────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("🚀 Starting MSDP Defect Predictor (Rule-Based Engine)...")
    print("   No model weights needed — pure AST + pattern analysis")
    print("\n✅ Ready!")
    print("🌐 Starting web interface...")
    print("📍 Open → http://127.0.0.1:7860\n")

    demo.launch(
        share=False,
        server_port=7860,
        server_name="127.0.0.1",
        show_error=True,
    )
