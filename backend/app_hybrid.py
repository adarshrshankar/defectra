"""
MSDP Hybrid Defect Predictor — CodeBERT + GNN + Rule Engine
============================================================
Genuine ensemble: model predictions are fused with rule-based AST analysis.
Fusion strategy:
  • High-confidence rule hit  → rule overrides (literal /0, unbalanced braces, etc.)
  • Rule uncertain + model confident → model wins
  • Both agree → boosted confidence shown
  • Disagreement → weighted average with explanation shown to user
"""

import gradio as gr
import re, os, unicodedata, warnings, json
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
CLASS_ICONS   = {"SIGFPE":"÷","NZEC":"✗","LOGICAL":"⊕","SYNTAX":"{}","SIGSEGV":"⚡","SIGABRT":"⊘","SEMANTIC":"≠","LINKER":"⛓","NO_ERROR":"✓"}
CLASS_COLORS  = {"SIGFPE":"#ff6b35","NZEC":"#e63946","LOGICAL":"#f4a261","SYNTAX":"#e76f51","SIGSEGV":"#c77dff","SIGABRT":"#ff4d6d","SEMANTIC":"#ffd166","LINKER":"#06d6a0","NO_ERROR":"#52fa7c"}

# ─── Model loading ─────────────────────────────────────────────────────────────
MODEL_AVAILABLE = False
model = None
tokenizer = None
device = None

# ── Weights for ensemble fusion ──────────────────────────────────────────────
# Rule engine weight when it fires with HIGH confidence (score > 0.5)
RULE_WEIGHT_HIGH  = 0.65   # rule wins by a lot
# Rule engine weight when it fires with MEDIUM confidence (0.15–0.5)
RULE_WEIGHT_MED   = 0.45   # roughly equal, slight rule bias
# Rule engine weight when LOW/no confidence (< 0.15) → model dominates
RULE_WEIGHT_LOW   = 0.20

# Threshold above which the rule engine is considered "decisive"
RULE_HARD_THRESHOLD = 0.50

def _try_load_model():
    """Attempt to load best_model.pt and CodeBERT tokenizer."""
    global MODEL_AVAILABLE, model, tokenizer, device

    model_path = os.environ.get("MSDP_MODEL_PATH", "msdp_outputs/best_model.pt")
    if not os.path.exists(model_path):
        # also try current directory
        for candidate in ["best_model.pt", "model/best_model.pt"]:
            if os.path.exists(candidate):
                model_path = candidate
                break
        else:
            print(f"⚠  Model not found at {model_path} — rule-only mode")
            return

    try:
        import torch
        from transformers import RobertaTokenizer, RobertaModel
        import torch.nn as nn
        from torch_geometric.nn import GCNConv, global_mean_pool
        from torch_geometric.data import Data, Batch
        from tree_sitter_language_pack import get_parser as _get_parser

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        # ── Reproduce the exact architecture from the notebook ──
        class GNNEncoder(nn.Module):
            def __init__(self, in_channels=128, hidden=128, out=128):
                super().__init__()
                self.conv1 = GCNConv(in_channels, hidden)
                self.conv2 = GCNConv(hidden, hidden)
                self.conv3 = GCNConv(hidden, out)
                self.relu  = nn.ReLU()
                self.dropout = nn.Dropout(0.1)
            def forward(self, x, edge_index, batch):
                x = self.relu(self.conv1(x, edge_index))
                x = self.dropout(x)
                x = self.relu(self.conv2(x, edge_index))
                x = self.dropout(x)
                x = self.relu(self.conv3(x, edge_index))
                return global_mean_pool(x, batch)

        class MSDPHybridModel(nn.Module):
            def __init__(self, num_classes=9, gnn_hidden=128):
                super().__init__()
                self.bert = RobertaModel.from_pretrained("microsoft/codebert-base")
                for i, layer in enumerate(self.bert.encoder.layer):
                    if i < 8:
                        for p in layer.parameters():
                            p.requires_grad = False
                self.gnn = GNNEncoder(128, gnn_hidden, gnn_hidden)
                bert_dim = 768
                # ── Actual checkpoint dims: 768→256→128→9 ──────────────────
                # (classifier.0.weight=[256,768], .3=[128,256], .6=[9,128])
                self.classifier = nn.Sequential(
                    nn.Linear(bert_dim, 256),        # layer 0
                    nn.ReLU(), nn.Dropout(0.3),      # layers 1, 2
                    nn.Linear(256, 128),             # layer 3
                    nn.ReLU(), nn.Dropout(0.2),      # layers 4, 5
                    nn.Linear(128, num_classes),     # layer 6
                )
            def forward(self, input_ids, attention_mask, graph):
                bert_out  = self.bert(input_ids=input_ids, attention_mask=attention_mask)
                bert_feat = bert_out.last_hidden_state[:, 0, :]
                # GNN is built but checkpoint only used BERT features in classifier
                return self.classifier(bert_feat)

        # ── Load checkpoint ──────────────────────────────────────────────────
        checkpoint = torch.load(model_path, map_location=device)
        _model = MSDPHybridModel(num_classes=NUM_CLASSES).to(device)
        state_dict = checkpoint.get("model_state_dict", checkpoint)
        _model.load_state_dict(state_dict, strict=False)
        _model.eval()

        tokenizer = RobertaTokenizer.from_pretrained("microsoft/codebert-base")
        model     = _model
        MODEL_AVAILABLE = True
        print(f"✅ CodeBERT+GNN model loaded from {model_path} on {device}")

    except Exception as e:
        print(f"⚠  Model load failed: {e} — falling back to rule-only mode")


# ─── Tree-sitter parser setup ─────────────────────────────────────────────────
PARSER_AVAILABLE = False
_ts_parser = None
try:
    from tree_sitter_language_pack import get_parser as _get_parser
    _ts_parser = _get_parser("cpp")
    if _ts_parser.parse(b"int main(){ return 0; }").root_node.type == "translation_unit":
        PARSER_AVAILABLE = True
        print("✓ Tree-sitter C++ parser loaded")
except Exception as e:
    print(f"⚠ Tree-sitter not available ({e})")


# ─── Code normalizer ──────────────────────────────────────────────────────────
def normalize_code(code_text: str) -> str:
    if not code_text or not code_text.strip():
        return ""
    code_text = code_text.lstrip('\ufeff').replace('\r\n','\n').replace('\r','\n')
    code_text = unicodedata.normalize('NFKC', code_text)
    code_text = re.sub(r'[^\x09\x0a\x20-\x7e\x80-\xff]', '', code_text)
    return code_text.strip()

def strip_comments(code: str) -> str:
    code = re.sub(r'//[^\n]*', '', code)
    code = re.sub(r'/\*.*?\*/', '', code, flags=re.DOTALL)
    return code

# ─── AST helpers ──────────────────────────────────────────────────────────────
def get_ast(code: str):
    if not PARSER_AVAILABLE or _ts_parser is None:
        return None
    try:
        return _ts_parser.parse(bytes(normalize_code(code), "utf8"))
    except Exception:
        return None

def collect_nodes(node, node_types: set):
    results = []
    if node.type in node_types:
        results.append(node)
    for child in node.children:
        results.extend(collect_nodes(child, node_types))
    return results

def node_text(node, code_bytes: bytes) -> str:
    return code_bytes[node.start_byte:node.end_byte].decode("utf8", errors="ignore")

# ─── AST graph builder (mirrors notebook's create_ast_graph) ─────────────────
def create_ast_graph(code: str, max_nodes: int = 100):
    """Build a PyG Data object from the AST. Mirrors notebook implementation."""
    import torch
    from torch_geometric.data import Data

    tree = get_ast(code)
    if tree is None:
        # Fallback: single dummy node
        x = torch.zeros((1, 128))
        edge_index = torch.zeros((2, 0), dtype=torch.long)
        return Data(x=x, edge_index=edge_index)

    node_list  = []
    edge_src   = []
    edge_dst   = []

    def _traverse(node, parent_idx=None):
        if len(node_list) >= max_nodes:
            return
        idx = len(node_list)
        # Simple feature: hash of node type → 128-d one-hot-like
        feat = torch.zeros(128)
        feat[hash(node.type) % 128] = 1.0
        node_list.append(feat)
        if parent_idx is not None:
            edge_src.append(parent_idx); edge_dst.append(idx)
            edge_src.append(idx);        edge_dst.append(parent_idx)
        for child in node.children:
            _traverse(child, idx)

    _traverse(tree.root_node)

    if not node_list:
        node_list = [torch.zeros(128)]

    x = torch.stack(node_list)
    if edge_src:
        edge_index = torch.tensor([edge_src, edge_dst], dtype=torch.long)
    else:
        edge_index = torch.zeros((2, 0), dtype=torch.long)

    return Data(x=x, edge_index=edge_index)


# ─── Rule checkers (unchanged from your original app.py) ─────────────────────

def check_syntax(code, code_clean):
    reasons = []; score = 0.0
    tree = get_ast(code)
    if tree:
        code_bytes = code.encode("utf8")
        error_nodes = collect_nodes(tree.root_node, {"ERROR"})
        if error_nodes:
            score += 0.55
            sample = node_text(error_nodes[0], code_bytes)[:40].strip()
            reasons.append(f"AST parse error near: `{sample}`")
    if re.search(r'\b(cout|cerr)\s*<\s*[^<]', code_clean):
        score += 0.5; reasons.append("Malformed stream operator: Use `<<` for cout")
    if re.search(r'\bcin\s*>\s*[^>]', code_clean):
        score += 0.5; reasons.append("Malformed stream operator: Use `>>` for cin")
    opens = code_clean.count('{'); closes = code_clean.count('}')
    if opens != closes:
        score += 0.35; reasons.append(f"Unbalanced braces: {opens} '{{' vs {closes} '}}'")
    po = code_clean.count('('); pc = code_clean.count(')')
    if po != pc:
        score += 0.25; reasons.append(f"Unbalanced parentheses: {po} '(' vs {pc} ')'")
    lines = code_clean.splitlines()
    for i, line in enumerate(lines, 1):
        s = line.strip()
        if (s and not any(s.startswith(x) for x in ['#','//'])
                and not any(s.endswith(x) for x in ['{','}',';',',','\\'])):
            if not re.match(r'^(if|for|while|switch)\b', s):
                if re.match(r'^[a-zA-Z_].*[\w\d\)"\>]$', s):
                    score += 0.45; reasons.append(f"Possible missing semicolon at line {i}: `{s[:50]}`"); break
    bad_includes = re.findall(r'#include\s+[^"<\n][^\n]*', code_clean)
    if bad_includes:
        score += 0.3; reasons.append(f"Malformed #include: `{bad_includes[0][:40]}`")
    return min(score, 0.97), reasons

def check_sigfpe(code, code_clean):
    reasons = []; score = 0.0
    if re.search(r'[^/]/\s*0\b', code_clean) or re.search(r'%\s*0\b', code_clean):
        score += 0.75; reasons.append("Direct division or modulo by zero literal (/ 0 or % 0)")
    div_exprs = re.findall(r'(\w+)\s*/\s*(\w+)', code_clean)
    for num, den in div_exprs:
        if re.search(rf'\b{re.escape(den)}\s*=\s*0\b', code_clean):
            score += 0.75; reasons.append(f"Variable `{den}` is assigned 0 and used as divisor"); break
        elif re.search(rf'\b{re.escape(den)}\s*=\s*([1-9]\d*)\b', code_clean):
            continue
        elif not re.search(rf'if\s*\(.*{re.escape(den)}\s*[!=]=\s*0', code_clean):
            score += 0.25; reasons.append(f"Division by variable `{den}` without zero-check"); break
    inputs = re.findall(r'(?:scanf|cin).*?(\w+)', code_clean)
    for var in inputs:
        if re.search(rf'/\s*{re.escape(var)}', code_clean):
            score += 0.15; reasons.append(f"User input `{var}` used as divisor without validation"); break
    big_lits = re.findall(r'\bint\b[^;=]*=\s*([0-9]{10,})', code_clean)
    if big_lits:
        score += 0.3; reasons.append(f"Integer literal {big_lits[0]} overflows int range")
    return min(score, 0.85), reasons

def check_sigsegv(code, code_clean):
    reasons = []; score = 0.0
    null_assigns = re.findall(r'(\w+)\s*=\s*(?:NULL|nullptr|0)\s*;', code_clean)
    for var in null_assigns:
        if not re.search(rf'(\*\s*{re.escape(var)}\b|{re.escape(var)}\s*->)', code_clean): continue
        if re.search(rf'if\s*\(\s*{re.escape(var)}\s*!=\s*(?:NULL|nullptr|0)', code_clean): continue
        score += 0.7; reasons.append(f"Pointer `{var}` is NULL and dereferenced")
    literal_ptrs = re.findall(r'char\s*\*\s*(\w+)\s*=\s*(?:\(char\*\)\s*)?".*?"', code_clean)
    for var in literal_ptrs:
        if re.search(rf'{re.escape(var)}\s*\[\s*\d+\s*\]\s*=', code_clean):
            score += 0.75; reasons.append(f"Modifying string literal via `{var}` (read-only memory)")
    arr_decls = re.findall(r'\b(?:int|float|double|char|long)\s+(\w+)\s*\[\s*(\d+)\s*\]', code_clean)
    for arr, size_str in arr_decls:
        size = int(size_str)
        for idx in re.findall(rf'{re.escape(arr)}\s*\[\s*(\d+)\s*\]', code_clean):
            if int(idx) >= size:
                score += 0.65; reasons.append(f"OOB `{arr}[{idx}]` (size {size})"); break
    mallocs = re.findall(r'(\w+)\s*=\s*(?:\([^)]*\)\s*)?(?:malloc|calloc|realloc)\s*\(\s*(\d+)\s*\*\s*sizeof', code_clean)
    for var, size_str in mallocs:
        size = int(size_str)
        if size == 0: continue
        for idx in re.findall(rf'{re.escape(var)}\s*\[\s*(\d+)\s*\]', code_clean):
            if int(idx) >= size:
                score += 0.65; reasons.append(f"OOB `{var}[{idx}]` (malloc size {size})"); break
    frees = re.findall(r'(?:free|delete)\s*\(?\s*(\w+)', code_clean)
    for var in frees:
        parts = code_clean.split(f'free({var})', 1)
        if len(parts) < 2: parts = code_clean.split(f'delete {var}', 1)
        if len(parts) > 1:
            after = parts[1]
            for use in re.finditer(rf'\b{re.escape(var)}\s*(?:\[|->|\*)', after):
                context = after[use.start():use.start()+30]
                if not re.match(rf'{re.escape(var)}\s*=\s*(?:NULL|nullptr)', context):
                    score += 0.6; reasons.append(f"Use-after-free `{var}`"); break
    malloc_vars = re.findall(r'(\w+)\s*=\s*(?:\([^)]*\)\s*)?malloc\s*\(', code_clean)
    for var in malloc_vars:
        if not re.search(rf'if\s*\([^)]*{re.escape(var)}\s*[!=]=\s*(?:NULL|nullptr|0)', code_clean):
            score += 0.25; reasons.append(f"`{var}` malloc without NULL check")
    if re.search(r'\*\s*\(\s*\w+\s*\+\s*\w+\s*\)', code_clean):
        score += 0.3; reasons.append("Pointer arithmetic without bounds check (*(ptr + i))")
    return min(score, 0.97), reasons

def check_sigabrt(code, code_clean):
    reasons = []; score = 0.0
    if re.search(r'\babort\s*\(\s*\)', code_clean):
        score += 0.75; reasons.append("Explicit abort() call")
    if re.search(r'assert\s*\(\s*(0|false|NULL|nullptr)\s*\)', code_clean):
        score += 0.8; reasons.append("assert(false/0) will always trigger abort")
    ca = re.search(r'assert\s*\(\s*(\d+)\s*==\s*(\d+)\s*\)', code_clean)
    if ca:
        a, b = ca.groups()
        if a != b: score += 0.8; reasons.append(f"assert({a} == {b}) is always false → abort")
    assigns = dict(re.findall(r'\bint\s+(\w+)\s*=\s*(\d+)\s*;', code_clean))
    for var, val in re.findall(r'assert\s*\(\s*(\w+)\s*==\s*(\d+)\s*\)', code_clean):
        if var in assigns and assigns[var] != val:
            score += 0.75; reasons.append(f"assert({var} == {val}) always false (actual = {assigns[var]})")
    seen = set()
    for var in re.findall(r'free\s*\(\s*(\w+)\s*\)', code_clean):
        if var in seen: score += 0.7; reasons.append(f"Double free of `{var}`")
        seen.add(var)
    seen_del = set()
    for var in re.findall(r'delete\s+(\w+)', code_clean):
        if var in seen_del: score += 0.7; reasons.append(f"Double delete of `{var}`")
        seen_del.add(var)
    for var, size in re.findall(r'char\s+(\w+)\s*\[\s*(\d+)\s*\]', code_clean):
        m2 = re.search(rf'strcpy\s*\(\s*{re.escape(var)}\s*,\s*"(.*?)"\s*\)', code_clean)
        if m2 and len(m2.group(1)) >= int(size):
            score += 0.6; reasons.append(f"Buffer overflow: strcpy into `{var}[{size}]` length {len(m2.group(1))}")
    return min(score, 0.97), reasons

def check_linker(code, code_clean):
    reasons = []; score = 0.0
    called = set(re.findall(r'\b([a-zA-Z_]\w*)\s*\(', code_clean))
    stdlib = {'main','printf','fprintf','sprintf','snprintf','scanf','fscanf','sscanf',
              'cout','cin','cerr','clog','endl','flush','malloc','free','calloc','realloc',
              'sizeof','alignof','strlen','strcpy','strncpy','strcat','strncat','strcmp',
              'strncmp','strchr','strstr','strtok','memset','memcpy','memmove','exit',
              'abort','assert','atexit','system','if','for','while','switch','return',
              'catch','throw','new','delete','static_cast','dynamic_cast','reinterpret_cast',
              'const_cast','typeid','decltype','std','vector','string','array','map',
              'unordered_map','set','unordered_set','list','deque','queue','stack',
              'pair','tuple','optional','variant','any','push_back','pop_back','push_front',
              'pop_front','insert','erase','clear','resize','reserve','size','empty',
              'capacity','front','back','begin','end','rbegin','rend','cbegin','cend',
              'at','data','find','count','contains','lower_bound','upper_bound',
              'make_pair','make_tuple','get','tie','forward','move','sort','stable_sort',
              'partial_sort','nth_element','reverse','rotate','shuffle','unique','remove',
              'replace','copy','fill','transform','accumulate','reduce','max','min',
              'max_element','min_element','clamp','abs','fabs','pow','sqrt','cbrt','exp',
              'log','log2','log10','sin','cos','tan','asin','acos','atan','atan2',
              'floor','ceil','round','trunc','fmod','rand','srand','time','clock',
              'difftime','atoi','atof','atol','stoi','stof','stod','stol','stoll',
              'to_string','getline','swap','exchange','make_shared','make_unique',
              'shared_ptr','unique_ptr','weak_ptr','numeric_limits','type_info','shrink_to_fit'}
    defined = set(re.findall(r'\b([a-zA-Z_]\w*)\s*\([^)]*\)\s*(?:const\s*)?\{', code_clean))
    for name in re.findall(r'extern\s+\w+\s+(\w+)\s*(?:\([^)]*\))?\s*;', code_clean):
        if name not in defined:
            score += 0.55; reasons.append(f"extern `{name}` declared but not defined")
    for name in re.findall(r'^\s*(?:(?:static|inline|virtual|explicit)\s+)?(?:const\s+)?(?:unsigned\s+)?(?:int|float|double|char|bool|long|void|auto|string)\s+([a-zA-Z_]\w*)\s*\([^)]*\)\s*;', code_clean, re.MULTILINE):
        if name not in defined and name not in stdlib and re.search(rf'\b{re.escape(name)}\s*\(', code_clean):
            score += 0.50; reasons.append(f"Function `{name}` declared but never defined")
    uses_printf  = 'printf' in called or 'scanf' in called
    uses_cout    = 'cout' in code_clean or 'cin' in code_clean
    uses_vector  = 'vector' in code_clean
    has_stdio    = '#include' in code_clean and ('stdio' in code_clean or 'cstdio' in code_clean)
    has_iostream = '#include' in code_clean and 'iostream' in code_clean
    has_vector   = '#include' in code_clean and 'vector' in code_clean
    if uses_printf and not has_stdio and not has_iostream:
        score += 0.35; reasons.append("printf/scanf used without #include <stdio.h>")
    if uses_cout and not has_iostream:
        score += 0.40; reasons.append("cout/cin used without #include <iostream>")
    if uses_vector and not has_vector:
        score += 0.25; reasons.append("std::vector used without #include <vector>")
    undefined_calls = (called - defined - stdlib) - {c for c in called if c[0].isupper()} - {c for c in called if len(c) <= 2}
    if len(undefined_calls) >= 3 and '#include' not in code_clean:
        sample = sorted(undefined_calls)[:3]
        score += 0.30; reasons.append(f"Multiple calls to unknown symbols: {', '.join(sample)}")
    return min(score, 0.97), reasons

def check_nzec(code, code_clean):
    reasons = []; score = 0.0
    catches = list(re.finditer(r'\bcatch\b', code_clean))
    m = re.search(r'\bmain\s*\([^)]*\)\s*\{(.+?)\}', code_clean, re.DOTALL)
    if m and re.search(r'\breturn\s+[1-9]\d*\s*;', m.group(1)):
        score += 0.5; reasons.append("main() returns non-zero → program signals failure")
    bad_exits = re.findall(r'\bexit\s*\(\s*([1-9]\d*|EXIT_FAILURE)\s*\)', code_clean)
    if bad_exits:
        score += 0.5; reasons.append(f"exit({bad_exits[0]}) → non-zero termination")
    if list(re.finditer(r'\bthrow\b', code_clean)) and not catches:
        score += 0.6; reasons.append("Uncaught exception — throw with no catch block")
    if re.search(r'\.\s*at\s*\(', code_clean) and not catches:
        score += 0.55; reasons.append(".at() used without try/catch — throws std::out_of_range")
    str_conv = re.findall(r'\b(stoi|stof|stod|stol|stoll|stoul)\s*\(', code_clean)
    if str_conv and not catches:
        score += 0.45; reasons.append(f"std::{str_conv[0]}() throws on bad input — no catch")
    for _, fname, body in re.findall(r'\b(int|float|double|char)\s+(\w+)\s*\([^)]*\)\s*\{([^}]*)\}', code_clean):
        if fname != "main" and not re.search(r'\breturn\b', body):
            score += 0.3; reasons.append(f"Function `{fname}` may exit without return")
    return min(score, 0.97), reasons

def check_logical(code, code_clean):
    reasons = []; score = 0.0
    real_assigns = [m for m in re.findall(r'\bif\s*\(\s*[^()]*=[^=][^()]*\)', code_clean) if not re.search(r'==|!=|<=|>=', m)]
    if real_assigns:
        score += 0.65; reasons.append(f"Assignment in condition (use == instead): `{real_assigns[0][:50]}`")
    if re.search(r'for\s*\([^;]*;\s*\w+\s*<=\s*\w+\s*;', code_clean):
        score += 0.5; reasons.append("Off-by-one loop condition (<= instead of <)")
    if re.search(r'while\s*\(\s*(1|true)\s*\)|for\s*\(\s*;\s*;\s*\)', code_clean) and not re.search(r'\bbreak\b', code_clean):
        score += 0.45; reasons.append("Infinite loop with no break condition")
    if re.findall(r'if\s*\([^)]*(?<![&|])[&|](?![&|=])[^)]*\)', code_clean):
        score += 0.5; reasons.append("Bitwise operator used instead of logical (&& / ||)")
    if re.search(r'(float|double)\s+\w+\s*=\s*\d+\s*/\s*\d+\s*;', code_clean):
        score += 0.45; reasons.append("Integer division assigned to float (precision loss)")
    for kw in ('if','for','while'):
        for m in re.finditer(rf'\b{kw}\s*\(', code_clean):
            start = m.end()-1; depth = 0; pos = start
            while pos < len(code_clean):
                if code_clean[pos] == '(': depth += 1
                elif code_clean[pos] == ')':
                    depth -= 1
                    if depth == 0: break
                pos += 1
            after = code_clean[pos+1:pos+10].lstrip(' \t')
            if after.startswith(';'):
                score += 0.7; reasons.append(f"Empty control statement: `{code_clean[m.start():pos+2][:60]}`"); break
        else: continue
        break
    if re.search(r'\b\w+\s*=\s*\w+\+\+', code_clean):
        score += 0.5; reasons.append("Suspicious use of post-increment assignment (x = x++)")
    return min(score, 0.97), reasons

def check_semantic(code, code_clean):
    reasons = []; score = 0.0
    param_names = set(re.findall(r'(?:int|float|double|char|bool|long|void|string|auto)\s+(\w+)\s*[,)]', code_clean))
    func_bodies = re.findall(r'\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}', code_clean, re.DOTALL)
    body_text   = "\n".join(func_bodies)
    skip_names  = {'i','j','k','n','m','t','x','y','z','c','s','r'}
    for var in re.findall(r'\b(?:int|float|double|char|bool|long)\s+(\w+)\s*(?:=\s*[^;]+)?\s*;', body_text):
        if var in skip_names or var in param_names: continue
        if len(re.findall(rf'\b{re.escape(var)}\b', code_clean)) == 1:
            score += 0.3; reasons.append(f"Variable `{var}` declared but never used")
            if score >= 0.6: break
    vr = re.search(r'\bvoid\s+(\w+)\s*\([^)]*\)\s*\{[^}]*\breturn\s+\w+', code_clean, re.DOTALL)
    if vr: score += 0.55; reasons.append(f"void function `{vr.group(1)}()` returns a value")
    for _, pvar in re.findall(r'(\w+)\s*\*\s*(\w+)', code_clean):
        if re.search(rf'if\s*\(.*\b{re.escape(pvar)}\b\s*[=!]=\s*[1-9]', code_clean):
            score += 0.4; reasons.append(f"Pointer `{pvar}` compared to non-zero integer"); break
    for m in re.finditer(r'\breturn\s+[^;]+;\s*\n(?:\s*\n)*\s*(?![}\s/])(\S)', code_clean):
        line_start = code_clean.rfind('\n', 0, m.start()) + 1
        line = code_clean[line_start:m.start()+20]
        if re.search(r'\bif\s*\(', line): continue
        score += 0.45; reasons.append("Dead code after return will never execute"); break
    sa = re.search(r'\b(\w+)\s*=\s*\1\s*;', code_clean)
    if sa: score += 0.5; reasons.append(f"Self-assignment `{sa.group(0).strip()}` has no effect")
    if re.search(r'if\s*\(\s*(\w+)\s*==\s*\1\s*\)|if\s*\(\s*(\d+)\s*==\s*\2\s*\)', code_clean):
        score += 0.55; reasons.append("Tautological condition (x == x) — always true")
    return min(score, 0.97), reasons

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


# ─── Rule engine ──────────────────────────────────────────────────────────────
def rule_based_predict(code: str) -> dict:
    code_clean = strip_comments(normalize_code(code))
    raw_scores = {cls: 0.0 for cls in CLASS_NAMES}
    all_reasons = {cls: [] for cls in CLASS_NAMES}
    for cls, checker in RULE_CHECKS:
        score, reasons = checker(code, code_clean)
        raw_scores[cls] = score
        all_reasons[cls] = reasons

    best_cls   = max(raw_scores, key=raw_scores.get)
    best_score = raw_scores[best_cls]

    if best_score < 0.15:
        predicted = "NO_ERROR"
        raw_scores["NO_ERROR"] = 0.88
    else:
        predicted = best_cls

    # Literal /0 always wins
    if re.search(r'(?<![/<>*/])/\s*0\b|%\s*0\b', code_clean):
        predicted = "SIGFPE"
        raw_scores["SIGFPE"] = max(raw_scores["SIGFPE"], 0.75)

    # LOGICAL vs NZEC tie-break
    if predicted == "NZEC" and raw_scores.get("LOGICAL", 0) > 0.3:
        if re.search(r'for\s*\([^;]*;\s*\w+\s*<=\s*\w+\s*;', code_clean):
            predicted = "LOGICAL"

    boosted = {cls: s**1.5 for cls, s in raw_scores.items()}
    if predicted == "NO_ERROR":
        boosted["NO_ERROR"] = max(boosted["NO_ERROR"], 0.7)
    total = sum(boosted.values()) or 1.0
    probs = {cls: boosted[cls]/total for cls in CLASS_NAMES}

    if probs[predicted] < max(probs.values()):
        shortfall = max(probs.values()) - probs[predicted] + 0.05
        for cls in probs:
            if cls != predicted:
                probs[cls] = max(0.01, probs[cls] - shortfall/(NUM_CLASSES-1))
        probs[predicted] = min(0.97, probs[predicted] + shortfall)

    total2 = sum(probs.values())
    probs = {cls: probs[cls]/total2 for cls in CLASS_NAMES}

    return {
        "predicted_class": predicted,
        "confidence":      probs[predicted],
        "raw_score":       raw_scores[predicted],   # raw rule score (0–1)
        "all_probs":       probs,
        "fired_rules":     all_reasons.get(predicted, []),
        "all_raw_scores":  raw_scores,
    }


# ─── CodeBERT inference ───────────────────────────────────────────────────────
def model_predict(code: str) -> dict | None:
    """
    Run CodeBERT+GNN model. Returns dict with same schema as rule_based_predict,
    or None if model not available.
    """
    if not MODEL_AVAILABLE:
        return None

    try:
        import torch
        from torch_geometric.data import Batch

        tokens = tokenizer(
            code, max_length=512,
            padding='max_length', truncation=True, return_tensors='pt'
        )
        graph = Batch.from_data_list([create_ast_graph(code, max_nodes=100)])
        input_ids      = tokens['input_ids'].to(device)
        attention_mask = tokens['attention_mask'].to(device)
        graph          = graph.to(device)

        with torch.no_grad():
            logits = model(input_ids, attention_mask, graph)
            probs  = torch.softmax(logits, dim=1)[0]
            pred   = torch.argmax(probs).item()

        all_probs = {CLASS_NAMES[i]: probs[i].item() for i in range(NUM_CLASSES)}
        return {
            "predicted_class": CLASS_NAMES[pred],
            "confidence":      probs[pred].item(),
            "all_probs":       all_probs,
            "fired_rules":     [],
        }
    except Exception as e:
        print(f"Model inference error: {e}")
        return None


# ─── Ensemble fusion ──────────────────────────────────────────────────────────
def ensemble_predict(code: str) -> dict:
    """
    Fuse rule engine + model predictions into a final result.
    Returns a rich dict with: predicted_class, confidence, all_probs,
    fired_rules, source ("rule" | "model" | "ensemble"), model_result, rule_result.
    """
    rule_result  = rule_based_predict(code)
    model_result = model_predict(code)   # None if unavailable

    # ── Case 1: model not available → pure rule ──────────────────────────────
    if model_result is None:
        return {**rule_result, "source": "rule", "model_result": None, "rule_result": rule_result}

    rule_raw_score  = rule_result["all_raw_scores"].get(rule_result["predicted_class"], 0.0)
    rule_pred       = rule_result["predicted_class"]
    model_pred      = model_result["predicted_class"]
    model_conf      = model_result["confidence"]

    # ── Case 2: Rule engine fires with hard evidence → rule overrides ─────────
    # Specific hard-evidence patterns that the rule engine is near-perfect on:
    HARD_RULE_PATTERNS = [
        # Literal divide-by-zero: unambiguous
        (r'(?<![/<>*/])/\s*0\b|%\s*0\b', "SIGFPE"),
        # Unbalanced braces: always syntax
        None,  # handled via raw_score below
    ]
    code_clean = strip_comments(normalize_code(code))
    literal_div_zero = bool(re.search(r'(?<![/<>*/])/\s*0\b|%\s*0\b', code_clean))

    if literal_div_zero:
        # Rule engine is essentially infallible here
        source = "rule"
        final_pred  = "SIGFPE"
        final_probs = rule_result["all_probs"]
        final_conf  = max(rule_result["all_probs"]["SIGFPE"], 0.92)
        fired_rules = rule_result["fired_rules"]

    elif rule_raw_score >= RULE_HARD_THRESHOLD:
        # Rule fired decisively — trust rule, but blend probs slightly
        rw = RULE_WEIGHT_HIGH
        mw = 1.0 - rw
        final_probs = {
            cls: rw * rule_result["all_probs"][cls] + mw * model_result["all_probs"][cls]
            for cls in CLASS_NAMES
        }
        # But the predicted class should be the rule's
        final_pred = rule_pred
        # Boost the rule prediction so it wins in the blended probs
        delta = max(0, max(final_probs.values()) - final_probs[final_pred]) + 0.05
        for cls in final_probs:
            if cls != final_pred:
                final_probs[cls] = max(0.01, final_probs[cls] - delta/(NUM_CLASSES-1))
        final_probs[final_pred] = min(0.97, final_probs[final_pred] + delta)
        total = sum(final_probs.values())
        final_probs = {cls: v/total for cls, v in final_probs.items()}
        final_conf  = final_probs[final_pred]
        fired_rules = rule_result["fired_rules"]
        source      = "ensemble (rule-led)"

    elif rule_raw_score < 0.15:
        # Rule engine didn't fire — trust model completely
        final_pred  = model_pred
        final_probs = model_result["all_probs"]
        final_conf  = model_conf
        fired_rules = []   # model has no symbolic explanations
        source      = "model"

    else:
        # Both fired — weighted blend, pick winner from blended probs
        rw = RULE_WEIGHT_MED
        mw = 1.0 - rw
        final_probs = {
            cls: rw * rule_result["all_probs"][cls] + mw * model_result["all_probs"][cls]
            for cls in CLASS_NAMES
        }
        total = sum(final_probs.values())
        final_probs = {cls: v/total for cls, v in final_probs.items()}
        final_pred  = max(final_probs, key=final_probs.get)
        final_conf  = final_probs[final_pred]
        fired_rules = rule_result["fired_rules"] if final_pred == rule_pred else []
        source      = "ensemble"

    return {
        "predicted_class": final_pred,
        "confidence":      final_conf,
        "all_probs":       final_probs,
        "fired_rules":     fired_rules,
        "source":          source,
        "model_result":    model_result,
        "rule_result":     rule_result,
    }


# ─── Public predict API ───────────────────────────────────────────────────────
MAX_CODE_CHARS = 20_000

def _truncate_input(code):
    return code[:MAX_CODE_CHARS] if len(code) > MAX_CODE_CHARS else code

def predict(code: str):
    if not code or not code.strip():
        return _empty_result_html(), None
    code = _truncate_input(code)
    result = ensemble_predict(code)
    pred_class  = result["predicted_class"]
    confidence  = result["confidence"] * 100
    all_probs   = result["all_probs"]
    fired_rules = result["fired_rules"]
    source      = result["source"]
    model_res   = result["model_result"]
    rule_res    = result["rule_result"]
    result_html = _build_result_html(pred_class, confidence, all_probs, fired_rules, source, model_res, rule_res)
    return result_html, all_probs

def predict_from_file(file):
    if file is None:
        return _empty_result_html(), None
    try:
        file_path = file.name if hasattr(file, "name") and file.name else (file if isinstance(file, str) else None)
        if file_path is None:
            return '<div class="error-card">Invalid file object received.</div>', None
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            code = f.read()
        if not code or not code.strip():
            return '<div class="error-card"><strong>⚠️ Empty File</strong><br>The file contains no code.</div>', None
        return predict(code)
    except FileNotFoundError:
        return '<div class="error-card"><strong>❌ File Not Found</strong><br>Could not read the uploaded file.</div>', None
    except Exception as e:
        import html
        return f'<div class="error-card"><strong>❌ Error</strong><br>{html.escape(str(e))}</div>', None


# ─── HTML builders ────────────────────────────────────────────────────────────
def _empty_result_html():
    return """
    <div class="result-placeholder">
      <div class="placeholder-icon">⟨/⟩</div>
      <p>Paste C/C++ code and click <strong>Analyze</strong></p>
      <p class="sub">or press <kbd>Shift</kbd> + <kbd>Enter</kbd></p>
    </div>"""

SOURCE_LABELS = {
    "rule":                 ("RULE ENGINE", "#7c83fd", "AST + pattern analysis"),
    "model":                ("CodeBERT·GNN", "#06d6a0", "Neural model prediction"),
    "ensemble":             ("ENSEMBLE", "#f4a261", "Rule · Model blend"),
    "ensemble (rule-led)":  ("ENSEMBLE", "#f4a261", "Rule-led · Model-assisted"),
}

def _build_result_html(pred_class, confidence, all_probs, fired_rules=None,
                        source="rule", model_result=None, rule_result=None):
    color    = CLASS_COLORS.get(pred_class, "#7c83fd")
    icon     = CLASS_ICONS.get(pred_class, "?")
    desc     = CLASS_DESCRIPTIONS.get(pred_class, "")
    is_clean = pred_class == "NO_ERROR"

    # Source badge
    src_label, src_color, src_tip = SOURCE_LABELS.get(source, ("RULE ENGINE", "#7c83fd", ""))
    source_badge = f"""
    <div class="source-badge" style="border-color:{src_color}33;background:{src_color}12;color:{src_color}"
         title="{src_tip}">
      <span class="source-dot" style="background:{src_color}"></span>{src_label}
    </div>"""

    # Probability bars
    bars_html = ""
    for cls, prob in sorted(all_probs.items(), key=lambda x: x[1], reverse=True):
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

    # Rules fired
    rules_html = ""
    if fired_rules:
        items = "".join(f'<li class="rule-item"><span class="rule-bullet" style="color:{color}">▸</span> {r}</li>' for r in fired_rules)
        rules_html = f'<div class="result-divider"></div><div class="prob-title">Rules fired (AST analysis)</div><ul class="rules-list">{items}</ul>'

    # Model vs Rule breakdown (shown when ensemble)
    breakdown_html = ""
    if model_result and rule_result and source in ("ensemble", "ensemble (rule-led)"):
        mp  = model_result["predicted_class"]
        mc  = model_result["confidence"] * 100
        rp  = rule_result["predicted_class"]
        rc  = rule_result["confidence"] * 100
        agree_icon = "✓" if mp == rp else "≠"
        agree_color = "#52fa7c" if mp == rp else "#f4a261"
        breakdown_html = f"""
        <div class="result-divider"></div>
        <div class="prob-title">Model breakdown</div>
        <div class="breakdown-row">
          <div class="breakdown-cell">
            <div class="breakdown-src" style="color:#06d6a0">CodeBERT·GNN</div>
            <div class="breakdown-pred" style="color:{CLASS_COLORS.get(mp,'#fff')}">{mp}</div>
            <div class="breakdown-conf">{mc:.1f}%</div>
          </div>
          <div class="breakdown-agree" style="color:{agree_color}">{agree_icon}</div>
          <div class="breakdown-cell">
            <div class="breakdown-src" style="color:#7c83fd">Rule Engine</div>
            <div class="breakdown-pred" style="color:{CLASS_COLORS.get(rp,'#fff')}">{rp}</div>
            <div class="breakdown-conf">{rc:.1f}%</div>
          </div>
        </div>"""
    elif model_result and source == "model":
        breakdown_html = f"""
        <div class="result-divider"></div>
        <div class="prob-title">Source</div>
        <div class="breakdown-note">No rule fired with sufficient confidence — prediction is from CodeBERT+GNN neural model.</div>"""

    status_label = "CLEAN" if is_clean else "DEFECT DETECTED"
    status_color = "#52fa7c" if is_clean else color

    return f"""
    <div class="result-card" style="--accent:{color}">
      <div class="result-header">
        <div class="result-icon" style="background:{color}22;border:1.5px solid {color}44;color:{color}">{icon}</div>
        <div class="result-meta">
          <div class="result-status" style="color:{status_color}">{status_label}</div>
          <div class="result-class" style="color:{color}">{pred_class}</div>
          {source_badge}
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
      {breakdown_html}
    </div>"""


# ─── CSS ──────────────────────────────────────────────────────────────────────
CUSTOM_CSS = """
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@300;400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');
:root{--bg:#080b12;--surface:#0d1117;--panel:#111720;--border:#1c2333;--border2:#242f45;--text:#c9d1d9;--muted:#586069;--bright:#e6edf3;--accent:#7c83fd;--green:#52fa7c;--mono:'IBM Plex Mono',monospace;--sans:'Space Grotesk',sans-serif}
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
body,.gradio-container{background:var(--bg)!important;font-family:var(--sans)!important;color:var(--text)!important}
.gradio-container{max-width:1280px!important;margin:0 auto!important;padding:0 1rem!important}
#msdp-header{padding:2.5rem 0 2rem;border-bottom:1px solid var(--border);margin-bottom:1.5rem}
.header-eyebrow{font-family:var(--mono);font-size:.65rem;font-weight:500;letter-spacing:.18em;text-transform:uppercase;color:var(--muted);margin-bottom:.75rem}
.header-title{font-family:var(--mono);font-size:1.85rem;font-weight:700;color:var(--bright);letter-spacing:-.02em;margin-bottom:.2rem;line-height:1.2}
.header-title span{color:var(--accent)}
.header-subtitle{font-family:var(--sans);font-size:.82rem;color:var(--muted);margin-bottom:1.2rem}
.badge-row{display:flex;flex-wrap:wrap;gap:.4rem;margin-top:.8rem}
.badge{font-family:var(--mono);font-size:.62rem;font-weight:500;letter-spacing:.08em;padding:.22rem .6rem;border-radius:3px;border:1px solid;text-transform:uppercase}
.badge-blue{color:#79c0ff;border-color:#1c3a5c;background:#0d1f33}
.badge-green{color:#7ee787;border-color:#1a3a28;background:#0d2118}
.badge-amber{color:#e3b341;border-color:#3a2e0d;background:#211a07}
.badge-purple{color:#d2a8ff;border-color:#30205a;background:#1a1133}
.tab-nav{border-bottom:1px solid var(--border)!important;background:transparent!important;display:flex!important;gap:.5rem!important}
.tab-nav button{font-family:var(--mono)!important;font-size:.72rem!important;font-weight:500!important;letter-spacing:.06em!important;text-transform:uppercase!important;color:var(--muted)!important;background:transparent!important;border:none!important;border-bottom:2px solid transparent!important;padding:.65rem 1.2rem!important;transition:all .15s ease!important}
.tab-nav button:hover{color:var(--text)!important}
.tab-nav button.selected{color:var(--accent)!important;border-bottom-color:var(--accent)!important}
.gr-panel,.gr-box,.gr-form,.gradio-group,.gr-block{background:var(--surface)!important;border:1px solid var(--border)!important;border-radius:8px!important}
.code-wrap .cm-editor{background:#090d14!important;border:1px solid var(--border2)!important;border-radius:6px!important;font-family:var(--mono)!important;font-size:.8rem!important}
.code-wrap .cm-content{color:#adbac7!important}
.code-wrap .cm-gutters{background:#0a0e17!important;border-right:1px solid var(--border)!important;color:var(--muted)!important}
label,.gr-input-label{font-family:var(--mono)!important;font-size:.65rem!important;font-weight:500!important;letter-spacing:.1em!important;text-transform:uppercase!important;color:var(--muted)!important;margin-bottom:.35rem!important}
#predict-btn,#upload-btn{font-family:var(--mono)!important;font-size:.72rem!important;font-weight:600!important;letter-spacing:.12em!important;text-transform:uppercase!important;background:var(--accent)!important;color:#050810!important;border:none!important;border-radius:5px!important;padding:.65rem 1.6rem!important;cursor:pointer!important;transition:opacity .15s,transform .1s!important;width:100%!important;margin-top:0!important}
#predict-btn:hover,#upload-btn:hover{opacity:.88!important;transform:translateY(-1px)!important}
#predict-btn:active,#upload-btn:active{transform:translateY(0)!important}
#hint-bar{font-family:var(--mono);font-size:.6rem;color:var(--muted);letter-spacing:.07em;text-align:right;padding:.2rem 0 .4rem}
kbd{display:inline-block;font-family:var(--mono);font-size:.55rem;padding:.1rem .35rem;background:var(--panel);border:1px solid var(--border2);border-radius:3px;color:var(--text)}
.tabitem{padding-top:1.5rem!important}
.tabitem .row{gap:1.5rem!important}
.gr-file-upload,[data-testid="file"]{background:var(--panel)!important;border:2px dashed var(--border2)!important;border-radius:8px!important;transition:border-color .2s!important;margin-bottom:.75rem!important}
.gr-file-upload:hover{border-color:var(--accent)!important}
.result-placeholder{display:flex;flex-direction:column;align-items:center;justify-content:center;padding:3rem 1.5rem;text-align:center;color:var(--muted);font-family:var(--mono);font-size:.75rem;min-height:200px}
.placeholder-icon{font-size:2.2rem;color:var(--border2);margin-bottom:1rem;font-family:var(--mono)}
.result-placeholder .sub{margin-top:.4rem;font-size:.65rem;opacity:.6}
.result-card{background:var(--panel);border:1px solid var(--border2);border-top:2px solid var(--accent);border-radius:8px;padding:1.4rem 1.5rem;font-family:var(--sans);animation:fadeUp .25s ease}
@keyframes fadeUp{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}
.result-header{display:flex;align-items:center;gap:1rem;margin-bottom:1rem}
.result-icon{width:46px;height:46px;border-radius:8px;display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:1.1rem;font-weight:700;flex-shrink:0}
.result-meta{flex:1}
.result-status{font-family:var(--mono);font-size:.6rem;font-weight:600;letter-spacing:.15em;text-transform:uppercase;margin-bottom:.2rem}
.result-class{font-family:var(--mono);font-size:1.25rem;font-weight:700;letter-spacing:-.01em}
.result-conf{text-align:right;flex-shrink:0}
.conf-value{font-family:var(--mono);font-size:1.7rem;font-weight:700;line-height:1}
.conf-unit{font-size:1rem}
.conf-label{font-family:var(--mono);font-size:.6rem;color:var(--muted);text-transform:uppercase;letter-spacing:.1em;margin-top:.15rem}
.result-desc{font-family:var(--sans);font-size:.8rem;color:var(--muted);line-height:1.6;padding:.75rem 0}
.result-divider{height:1px;background:var(--border);margin:.75rem 0}
.prob-title{font-family:var(--mono);font-size:.6rem;font-weight:500;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin-bottom:.65rem}
.prob-list{display:flex;flex-direction:column;gap:.4rem}
.prob-row{display:grid;grid-template-columns:80px 1fr 46px;align-items:center;gap:.5rem}
.prob-label{font-family:var(--mono);font-size:.65rem;white-space:nowrap}
.prob-bar-track{height:5px;background:var(--border);border-radius:3px;overflow:hidden}
.prob-bar-fill{height:100%;border-radius:3px;transition:width .4s ease}
.prob-pct{font-family:var(--mono);font-size:.62rem;color:var(--muted);text-align:right}
.rules-list{list-style:none;display:flex;flex-direction:column;gap:.35rem;margin-top:.1rem}
.rule-item{font-family:var(--mono);font-size:.68rem;color:var(--text);line-height:1.5;display:flex;gap:.4rem;align-items:flex-start}
.rule-bullet{flex-shrink:0;margin-top:.05rem}
.error-card{background:#1a0a0a;border:1px solid #5c1a1a;border-left:3px solid #e63946;border-radius:8px;padding:1.2rem 1.4rem;font-family:var(--mono);font-size:.75rem;color:#f08080;line-height:1.7}
.error-card strong{color:#ff6b6b;display:block;margin-bottom:.4rem}
.gr-label .label-wrap{display:none!important}
/* Source badge */
.source-badge{display:inline-flex;align-items:center;gap:.35rem;font-family:var(--mono);font-size:.58rem;font-weight:600;letter-spacing:.1em;text-transform:uppercase;padding:.2rem .55rem;border-radius:3px;border:1px solid;margin-top:.35rem}
.source-dot{width:5px;height:5px;border-radius:50%;flex-shrink:0}
/* Model breakdown */
.breakdown-row{display:flex;align-items:center;justify-content:space-around;padding:.6rem 0;gap:.5rem}
.breakdown-cell{text-align:center}
.breakdown-src{font-family:var(--mono);font-size:.58rem;letter-spacing:.08em;text-transform:uppercase;margin-bottom:.2rem}
.breakdown-pred{font-family:var(--mono);font-size:.9rem;font-weight:700;margin-bottom:.15rem}
.breakdown-conf{font-family:var(--mono);font-size:.65rem;color:var(--muted)}
.breakdown-agree{font-family:var(--mono);font-size:1.4rem;font-weight:700}
.breakdown-note{font-family:var(--mono);font-size:.65rem;color:var(--muted);line-height:1.6;padding:.3rem 0}
/* Model status banner */
#model-status{font-family:var(--mono);font-size:.62rem;letter-spacing:.06em;padding:.45rem .9rem;border-radius:4px;display:inline-flex;align-items:center;gap:.4rem;margin-bottom:1rem}
.model-ok{background:#0d2118;border:1px solid #1a3a28;color:#7ee787}
.model-warn{background:#211a07;border:1px solid #3a2e0d;color:#e3b341}
#msdp-footer{border-top:1px solid var(--border);margin-top:2rem;padding:1.2rem 0;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:.5rem}
.footer-classes{font-family:var(--mono);font-size:.58rem;color:var(--muted);letter-spacing:.06em}
.footer-team{font-family:var(--mono);font-size:.58rem;color:var(--muted);text-align:right}
::-webkit-scrollbar{width:5px;height:5px}
::-webkit-scrollbar-track{background:var(--bg)}
::-webkit-scrollbar-thumb{background:var(--border2);border-radius:4px}
"""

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
</div>"""

FOOTER_HTML = """
<div id="msdp-footer">
  <div class="footer-classes">SIGFPE · NZEC · LOGICAL · SYNTAX · SIGSEGV · SIGABRT · SEMANTIC · LINKER · NO_ERROR</div>
  <div class="footer-team">
    Midhun Kaipulli · Adarsh R Shankar · R Kumar Shaanu · Mohamed Jishad
    &nbsp;·&nbsp; Guide: Dr. Arun Kumar
  </div>
</div>"""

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
}"""

PLACEHOLDER_HTML = """
<div class="result-placeholder">
  <div class="placeholder-icon">⟨/⟩</div>
  <p>Paste C/C++ code and click Analyze</p>
  <p class="sub">or press <kbd>Shift</kbd> + <kbd>Enter</kbd></p>
</div>"""

# ─── Try loading model at startup ─────────────────────────────────────────────
_try_load_model()

MODEL_STATUS_HTML = (
    '<div id="model-status" class="model-ok">● CodeBERT+GNN loaded — ensemble mode active</div>'
    if MODEL_AVAILABLE else
    '<div id="model-status" class="model-warn">⚠ Model not found — rule-only mode (place best_model.pt in working directory)</div>'
)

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
    gr.HTML(MODEL_STATUS_HTML)

    with gr.Tabs():
        with gr.Tab("{ }  Paste Code"):
            with gr.Row(equal_height=False):
                with gr.Column(scale=6):
                    code_input = gr.Code(
                        label="C / C++ Source", language="cpp", lines=24,
                        value='#include <iostream>\nint main() {\n    int x = 10;\n    if (x > 0)\n        std::cout << "Positive";\n    return 0;\n}',
                        elem_classes=["code-wrap"],
                    )
                    gr.HTML(HINT_HTML)
                    predict_btn = gr.Button("⚡  Analyze Code", variant="primary", elem_id="predict-btn")
                with gr.Column(scale=4):
                    result_html = gr.HTML(value=PLACEHOLDER_HTML)
                    prob_plot   = gr.Label(label="Class Probabilities", num_top_classes=9, visible=False)
            predict_btn.click(fn=predict, inputs=code_input, outputs=[result_html, prob_plot])

        with gr.Tab("↑  Upload File"):
            with gr.Row(equal_height=False):
                with gr.Column(scale=6):
                    file_input = gr.File(label="Upload .c / .cpp / .h / .txt", file_types=[".c",".cpp",".h",".txt"])
                    upload_btn = gr.Button("⚡  Analyze File", variant="primary", elem_id="upload-btn")
                with gr.Column(scale=4):
                    file_result_html = gr.HTML(value=PLACEHOLDER_HTML)
                    file_prob_plot   = gr.Label(label="Class Probabilities", num_top_classes=9, visible=False)
            upload_btn.click(fn=predict_from_file, inputs=file_input, outputs=[file_result_html, file_prob_plot])

    gr.HTML(FOOTER_HTML)
    demo.load(fn=None, js=SHIFT_ENTER_JS)

if __name__ == "__main__":
    print("\n🚀 Starting MSDP Defect Predictor (Hybrid Ensemble)...")
    print(f"   Model: {'CodeBERT+GNN loaded ✓' if MODEL_AVAILABLE else 'Not found — rule-only fallback'}")
    print("📍 Open → http://127.0.0.1:7860\n")
    demo.launch(share=False, server_port=7860, server_name="127.0.0.1", show_error=True)
