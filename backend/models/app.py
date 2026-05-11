"""
MSDP Hybrid Defect Predictor — Redesigned UI
"""
from flask import Flask, request, jsonify
from flask_cors import CORS
from model import MSDPHybridModel, CLASS_NAMES, NUM_CLASSES
import gradio as gr
import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import AutoTokenizer, AutoModel
from torch_geometric.data import Data, Batch
from torch_geometric.nn import GCNConv, global_mean_pool
from peft import get_peft_model, LoraConfig, TaskType
import re
import os
import unicodedata
import warnings
import sys
from pathlib import Path


warnings.filterwarnings("ignore")
sys.path.append(str(Path(__file__).parent))

app = Flask(__name__)
CORS(app)  # Add this line

# ─── Config ───────────────────────────────────────────────────────────────────
MODEL_PATH  = "best_model.pt"
CODEBERT    = "microsoft/codebert-base"
MAX_LENGTH  = 512
MAX_NODES   = 200
HIDDEN_SIZE = 768
GNN_HIDDEN  = 256
GNN_LAYERS  = 3
GNN_DROPOUT = 0.2
ATTN_HEADS  = 4
CLF_H1      = 256
CLF_H2      = 128
CLF_DROPOUT = 0.25
LORA_RANK   = 8
LORA_ALPHA  = 16
LORA_DROP   = 0.05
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

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# ─── Node type vocabulary ─────────────────────────────────────────────────────
node_type_vocab = {
    'translation_unit': 0, 'function_definition': 1, 'declaration': 2,
    'compound_statement': 3, 'if_statement': 4, 'for_statement': 5,
    'while_statement': 6, 'return_statement': 7, 'expression_statement': 8,
    'call_expression': 9, 'binary_expression': 10, 'identifier': 11,
    'number_literal': 12, 'string_literal': 13, 'pointer_declarator': 14,
    'array_declarator': 15, 'parameter_list': 16, 'argument_list': 17,
    'assignment_expression': 18, 'unary_expression': 19, 'cast_expression': 20,
    'subscript_expression': 21, 'field_expression': 22, 'init_declarator': 23,
    'pointer_expression': 24, 'sizeof_expression': 25, 'new_expression': 26,
    'delete_expression': 27, 'throw_statement': 28, 'try_statement': 29,
    'catch_clause': 30, 'template_declaration': 31, 'class_specifier': 32,
    'struct_specifier': 33, 'enum_specifier': 34, 'namespace_definition': 35,
    'using_declaration': 36, 'type_identifier': 37, 'field_declaration': 38,
    'function_declarator': 39, 'parameter_declaration': 40, 'init_list': 41,
    'ERROR': 42, 'UNKNOWN': 43
}

# ─── Tree-sitter parser setup ─────────────────────────────────────────────────
PARSER_AVAILABLE = False
parser = None

try:
    from tree_sitter_languages import get_parser as _get_parser
    parser = _get_parser("cpp")
    _test = parser.parse(b"int main(){ return 0; }")
    if _test.root_node.type == "translation_unit":
        PARSER_AVAILABLE = True
        print("✓ Tree-sitter C++ parser loaded successfully")
except Exception as e:
    print(f"⚠ Tree-sitter not available ({e}) — using token graph fallback")

# ─── Code normalizer ──────────────────────────────────────────────────────────
def normalize_code(code_text: str) -> str:
    if not code_text or not code_text.strip():
        return ""
    code_text = code_text.lstrip('\ufeff')
    code_text = code_text.replace('\r\n', '\n').replace('\r', '\n')
    code_text = unicodedata.normalize('NFKC', code_text)
    code_text = re.sub(r'[^\x09\x0a\x20-\x7e\x80-\xff]', '', code_text)
    return code_text.strip()


# ─── Token Graph Fallback ─────────────────────────────────────────────────────
def create_token_graph(code_text, max_nodes=MAX_NODES):
    tokens = re.findall(r'\w+|[^\w\s]', code_text)[:max_nodes]
    if len(tokens) < 2:
        tokens = ['empty']
    n = len(tokens)

    keywords = {
        'int','float','double','char','void','bool','long','short','unsigned',
        'signed','const','static','return','if','else','for','while','do',
        'break','continue','class','struct','new','delete','nullptr','true',
        'false','include','define','ifdef','endif','namespace','using','public',
        'private','protected','virtual','override','template','typename'
    }

    node_features = []
    for tok in tokens:
        feat = torch.zeros(GNN_HIDDEN)
        for j, ch in enumerate(tok[:8]):
            feat[j] = ord(ch) / 128.0
        feat[8]  = len(tok) / 20.0
        feat[9]  = 1.0 if tok.isupper() else 0.0
        feat[10] = 1.0 if tok.isdigit() else 0.0
        feat[11] = 1.0 if tok in keywords else 0.0
        feat[12] = 1.0 if tok in ('*', '&', '->', '.') else 0.0
        feat[13] = 1.0 if tok in ('/', '%') else 0.0
        feat[14] = 1.0 if tok in ('{', '}', '(', ')', '[', ']') else 0.0
        feat[15] = 1.0 if tok in ('nullptr', 'NULL', 'null') else 0.0
        node_features.append(feat)

    edges = []
    for i in range(n - 1):
        edges += [[i, i+1], [i+1, i]]
    for i in range(n - 2):
        edges += [[i, i+2], [i+2, i]]

    x = torch.stack(node_features)
    edge_index = torch.tensor(edges, dtype=torch.long).t().contiguous() if edges else torch.zeros((2, 0), dtype=torch.long)
    return Data(x=x, edge_index=edge_index)


# ─── AST Graph ────────────────────────────────────────────────────────────────
def create_ast_graph(code_text, max_nodes=MAX_NODES):
    global parser, PARSER_AVAILABLE

    if not PARSER_AVAILABLE or parser is None:
        return create_token_graph(code_text, max_nodes)

    try:
        normalized = normalize_code(code_text)
        tree = parser.parse(bytes(normalized, "utf8"))
        root_node = tree.root_node

        if root_node.has_error:
            error_ratio = sum(1 for n in root_node.children if n.has_error) / max(len(root_node.children), 1)
            if error_ratio > 0.7:
                return create_token_graph(code_text, max_nodes)

        nodes = []
        edges = []
        node_features = []

        def traverse(node, parent_idx=None, depth=0):
            if len(nodes) >= max_nodes:
                return None
            current_idx = len(nodes)
            nodes.append(node)

            node_type = node.type if node.type in node_type_vocab else 'UNKNOWN'
            type_id = node_type_vocab[node_type]

            feature = torch.zeros(GNN_HIDDEN)
            type_dim = type_id % min(64, GNN_HIDDEN)
            feature[type_dim] = 1.0

            base_idx = 64
            if GNN_HIDDEN > base_idx + 3:
                feature[base_idx]     = min(depth / 20.0, 1.0)
                feature[base_idx + 1] = min(len(node.children) / 10.0, 1.0)
                feature[base_idx + 2] = min((node.end_byte - node.start_byte) / 1000.0, 1.0)
                feature[base_idx + 3] = 1.0 if node.is_named else 0.0

            try:
                node_text = node.text.decode('utf8', errors='ignore').lower() if node.text else ''
                pattern_idx = 70
                if GNN_HIDDEN > pattern_idx + 20:
                    feature[pattern_idx]     = 1.0 if 'new'    in node_text else 0.0
                    feature[pattern_idx + 1] = 1.0 if 'delete' in node_text else 0.0
                    feature[pattern_idx + 2] = 1.0 if 'malloc' in node_text else 0.0
                    feature[pattern_idx + 3] = 1.0 if 'free'   in node_text else 0.0
                    feature[pattern_idx + 4] = 1.0 if '*'      in node_text else 0.0
                    feature[pattern_idx + 5] = 1.0 if '->'     in node_text else 0.0
                    feature[pattern_idx + 6] = 1.0 if '&'      in node_text else 0.0
                    feature[pattern_idx + 7] = 1.0 if 'null' in node_text or 'nullptr' in node_text else 0.0
                    feature[pattern_idx + 8] = 1.0 if node.type == 'binary_expression' and '/' in node_text else 0.0
                    feature[pattern_idx + 9] = 1.0 if '[' in node_text and ']' in node_text else 0.0
            except Exception:
                pass

            node_features.append(feature)

            if parent_idx is not None:
                edges.append([parent_idx, current_idx])
                edges.append([current_idx, parent_idx])

            prev_child_idx = None
            for child in node.children:
                if not child.is_named:
                    continue
                child_idx = traverse(child, current_idx, depth + 1)
                if child_idx is not None and prev_child_idx is not None:
                    edges.append([prev_child_idx, child_idx])
                prev_child_idx = child_idx

            return current_idx

        traverse(root_node, depth=0)

        if len(nodes) < 2 or len(edges) == 0:
            return create_token_graph(code_text, max_nodes)

        x = torch.stack(node_features)
        edge_index = torch.tensor(edges, dtype=torch.long).t().contiguous()
        edge_index = torch.unique(edge_index, dim=1)

        return Data(x=x, edge_index=edge_index)

    except Exception as e:
        return create_token_graph(code_text, max_nodes)


# ─── Model Classes ────────────────────────────────────────────────────────────
class CodeBERTEncoder(nn.Module):
    def __init__(self, model_name, lora_config):
        super().__init__()
        self.codebert = AutoModel.from_pretrained(model_name)
        self.codebert = get_peft_model(self.codebert, lora_config)

    def forward(self, input_ids, attention_mask):
        outputs = self.codebert(input_ids=input_ids, attention_mask=attention_mask)
        return outputs.last_hidden_state[:, 0, :]


class GNNEncoder(nn.Module):
    def __init__(self, input_dim, hidden_dim, output_dim, num_layers=3, dropout=0.1):
        super().__init__()
        self.num_layers = num_layers
        self.convs = nn.ModuleList()
        self.bns = nn.ModuleList()
        self.convs.append(GCNConv(input_dim, hidden_dim))
        self.bns.append(nn.BatchNorm1d(hidden_dim))
        for _ in range(num_layers - 2):
            self.convs.append(GCNConv(hidden_dim, hidden_dim))
            self.bns.append(nn.BatchNorm1d(hidden_dim))
        self.convs.append(GCNConv(hidden_dim, output_dim))
        self.bns.append(nn.BatchNorm1d(output_dim))
        self.dropout = nn.Dropout(dropout)

    def forward(self, x, edge_index, batch):
        for i in range(self.num_layers):
            x = self.convs[i](x, edge_index)
            x = self.bns[i](x)
            x = F.relu(x)
            x = self.dropout(x)
        return global_mean_pool(x, batch)


class ImprovedFusion(nn.Module):
    def __init__(self, hidden_size, num_heads=8, dropout=0.1):
        super().__init__()
        self.cross_attn = nn.MultiheadAttention(embed_dim=hidden_size, num_heads=num_heads,
                                                dropout=dropout, batch_first=True)
        self.norm1 = nn.LayerNorm(hidden_size)
        self.norm2 = nn.LayerNorm(hidden_size)
        self.ffn = nn.Sequential(
            nn.Linear(hidden_size, hidden_size * 4),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_size * 4, hidden_size)
        )
        self.dropout = nn.Dropout(dropout)

    def forward(self, v_sem, v_struct):
        v_sem = v_sem.unsqueeze(1)
        v_struct = v_struct.unsqueeze(1)
        attn_out, _ = self.cross_attn(query=v_sem, key=v_struct, value=v_struct)
        v_hybrid = self.norm1(v_sem + self.dropout(attn_out))
        ffn_out = self.ffn(v_hybrid)
        v_hybrid = self.norm2(v_hybrid + self.dropout(ffn_out))
        return v_hybrid.squeeze(1)


class MSDPHybridModel(nn.Module):
    def __init__(self):
        super().__init__()
        lora_config = LoraConfig(
            task_type=TaskType.FEATURE_EXTRACTION,
            r=LORA_RANK, lora_alpha=LORA_ALPHA, lora_dropout=LORA_DROP,
            target_modules=["query", "value"]
        )
        self.codebert_encoder = CodeBERTEncoder(CODEBERT, lora_config)
        self.gnn_encoder = GNNEncoder(
            input_dim=GNN_HIDDEN, hidden_dim=GNN_HIDDEN,
            output_dim=HIDDEN_SIZE, num_layers=GNN_LAYERS, dropout=GNN_DROPOUT
        )
        self.fusion = ImprovedFusion(
            hidden_size=HIDDEN_SIZE, num_heads=ATTN_HEADS, dropout=CLF_DROPOUT
        )
        self.classifier = nn.Sequential(
            nn.Linear(HIDDEN_SIZE, CLF_H1), nn.ReLU(), nn.Dropout(CLF_DROPOUT),
            nn.Linear(CLF_H1, CLF_H2),     nn.ReLU(), nn.Dropout(CLF_DROPOUT),
            nn.Linear(CLF_H2, NUM_CLASSES)
        )

    def forward(self, input_ids, attention_mask, graphs):
        v_sem = self.codebert_encoder(input_ids, attention_mask)
        v_struct = self.gnn_encoder(graphs.x, graphs.edge_index, graphs.batch)
        v_hybrid = self.fusion(v_sem, v_struct)
        return self.classifier(v_hybrid)


# ─── Load Model ───────────────────────────────────────────────────────────────
_model = None
_tokenizer = None

def load_model():
    global _model, _tokenizer
    if _model is None:
        print("Loading tokenizer...")
        _tokenizer = AutoTokenizer.from_pretrained(CODEBERT)
        print("Building MSDP Hybrid Model...")
        _model = MSDPHybridModel().to(DEVICE)  # imported from model.py

        if os.path.exists(MODEL_PATH):
            ckpt = torch.load(MODEL_PATH, map_location=DEVICE)
            state = ckpt.get("model_state_dict", ckpt)
            _model.load_state_dict(state, strict=False)
            print(f"✓ Loaded best_model.pt successfully")
        else:
            print(f"⚠ {MODEL_PATH} not found!")

        _model.eval()
    return _model, _tokenizer


# ─── Flask REST API ───────────────────────────────────────────────────────────

@app.route("/predict", methods=["POST"])
def api_predict():
    """
    POST /predict
    Request  JSON: { "code": "<source code string>" }
    Response JSON: {
        "class":      "SIGSEGV",
        "confidence": 0.9123,          ← float 0–1
        "probs": {
            "SIGFPE": 0.003,
            "NZEC":   0.001,
            ...                        ← all 9 classes
        }
    }
    Error JSON: { "error": "<message>" }, HTTP 400 / 500
    """
    data = request.get_json(silent=True)
    if not data or "code" not in data:
        return jsonify({"error": "Missing 'code' field in JSON body"}), 400

    code = data["code"]
    if not code or not code.strip():
        return jsonify({"error": "Code is empty"}), 400

    try:
        code = normalize_code(code)
        model, tokenizer = load_model()

        tokens = tokenizer(
            code,
            max_length=MAX_LENGTH,
            padding="max_length",
            truncation=True,
            return_tensors="pt",
        )
        graph     = Batch.from_data_list([create_ast_graph(code, MAX_NODES)]).to(DEVICE)
        input_ids = tokens["input_ids"].to(DEVICE)
        attn_mask = tokens["attention_mask"].to(DEVICE)

        with torch.no_grad():
            logits = model(input_ids, attn_mask, graph)
            probs  = torch.softmax(logits, dim=1)[0]

        pred_idx   = probs.argmax().item()
        pred_class = CLASS_NAMES[pred_idx]
        confidence = float(probs[pred_idx])
        all_probs  = {CLASS_NAMES[i]: float(probs[i]) for i in range(NUM_CLASSES)}

        return jsonify({
            "class":      pred_class,
            "confidence": confidence,
            "probs":      all_probs,
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/health", methods=["GET"])
def health():
    """Simple liveness probe the frontend can ping."""
    return jsonify({"status": "ok"})


# ─── Gradio Prediction (used by Gradio UI only) ───────────────────────────────
def predict(code: str):
    if not code or not code.strip():
        return _empty_result_html(), None

    code = normalize_code(code)
    model, tokenizer = load_model()

    tokens = tokenizer(code, max_length=MAX_LENGTH, padding="max_length",
                       truncation=True, return_tensors="pt")

    graph = Batch.from_data_list([create_ast_graph(code, MAX_NODES)]).to(DEVICE)
    input_ids = tokens["input_ids"].to(DEVICE)
    attn_mask = tokens["attention_mask"].to(DEVICE)

    with torch.no_grad():
        logits = model(input_ids, attn_mask, graph)
        probs = torch.softmax(logits, dim=1)[0]

    pred_idx = probs.argmax().item()
    pred_class = CLASS_NAMES[pred_idx]
    confidence = probs[pred_idx].item() * 100
    all_probs = {CLASS_NAMES[i]: float(probs[i]) for i in range(NUM_CLASSES)}

    result_html = _build_result_html(pred_class, confidence, all_probs)
    return result_html, all_probs


def predict_from_file(file):
    if file is None:
        return _empty_result_html(), None

    try:
        # Gradio File component best practice: always use .name for filepath mode
        if hasattr(file, "name") and file.name:
            file_path = file.name
        elif isinstance(file, str):
            file_path = file
        else:
            raise ValueError("Invalid file object received from Gradio")

        # Read the file safely
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            code = f.read()

        if not code or not code.strip():
            return '<div class="error-card">The uploaded file is empty or contains only whitespace.</div>', None

        return predict(code)

    except Exception as e:
        import traceback
        error_msg = str(e)
        if "No such file or directory" in error_msg or "Permission denied" in error_msg:
            error_msg = f"Could not read the uploaded file. Filename may contain special characters or the temp file was deleted."
        return f'''
        <div class="error-card" style="color:#ff6b6b;border-left:4px solid #ff6b6b;">
            <strong>❌ File Read Error</strong><br>
            {error_msg}<br><br>
            <small>Tip: Try renaming the file to remove spaces or special characters (e.g., "linker_0018_3.cpp")</small>
        </div>
        ''', None


def _empty_result_html():
    return """
    <div class="result-placeholder">
      <div class="placeholder-icon">⟨/⟩</div>
      <p>Paste C/C++ code and click <strong>Analyze</strong></p>
      <p class="sub">or press <kbd>Shift</kbd> + <kbd>Enter</kbd></p>
    </div>
    """


def _build_result_html(pred_class, confidence, all_probs):
    color = CLASS_COLORS.get(pred_class, "#7c83fd")
    icon  = CLASS_ICONS.get(pred_class, "?")
    desc  = CLASS_DESCRIPTIONS.get(pred_class, "")
    is_clean = pred_class == "NO_ERROR"

    # Confidence bar segments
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
    </div>
    """


# ─── Custom CSS ───────────────────────────────────────────────────────────────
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

.header-title span {
  color: var(--accent);
}

.header-subtitle {
  font-family: var(--sans);
  font-size: 0.82rem;
  color: var(--muted);
  margin-bottom: 1.2rem;
}

.badge-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  margin-top: 0.8rem;
}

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

.badge-blue  { color: #79c0ff; border-color: #1c3a5c; background: #0d1f33; }
.badge-green { color: #7ee787; border-color: #1a3a28; background: #0d2118; }
.badge-amber { color: #e3b341; border-color: #3a2e0d; background: #211a07; }
.badge-purple{ color: #d2a8ff; border-color: #30205a; background: #1a1133; }

/* ── Tabs ── */
.tabs {
  margin-top: 1.5rem !important;
}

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

.tab-nav button:hover {
  color: var(--text) !important;
}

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

/* Only apply panel style to actual content blocks, not button wrappers */
.block:not(:has(> button)):not(:has(> #predict-btn)):not(:has(> #upload-btn)) {
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: 8px !important;
}

/* Remove border/bg from button wrapper blocks */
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

.code-wrap .cm-content { color: #adbac7 !important; }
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

/* ── Analyze button ── */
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

#predict-btn:active, #upload-btn:active {
  transform: translateY(0) !important;
}

/* ── Hint text ── */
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

/* ── Tab content padding ── */
.tabitem {
  padding-top: 1.5rem !important;
}

/* ── Row gap between left and right columns ── */
.tabitem .row {
  gap: 1.5rem !important;
}

/* ── File upload ── */
.gr-file-upload, [data-testid="file"] {
  background: var(--panel) !important;
  border: 2px dashed var(--border2) !important;
  border-radius: 8px !important;
  transition: border-color 0.2s !important;
  margin-bottom: 0.75rem !important;
}

.gr-file-upload:hover {
  border-color: var(--accent) !important;
}

/* ── Result card (rendered via HTML component) ── */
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

.result-placeholder .sub {
  margin-top: 0.4rem;
  font-size: 0.65rem;
  opacity: 0.6;
}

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

.result-header {
  display: flex;
  align-items: center;
  gap: 1rem;
  margin-bottom: 1rem;
}

.result-icon {
  width: 46px;
  height: 46px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--mono);
  font-size: 1.1rem;
  font-weight: 700;
  flex-shrink: 0;
}

.result-meta { flex: 1; }

.result-status {
  font-family: var(--mono);
  font-size: 0.6rem;
  font-weight: 600;
  letter-spacing: 0.15em;
  text-transform: uppercase;
  margin-bottom: 0.2rem;
}

.result-class {
  font-family: var(--mono);
  font-size: 1.25rem;
  font-weight: 700;
  letter-spacing: -0.01em;
}

.result-conf { text-align: right; flex-shrink: 0; }

.conf-value {
  font-family: var(--mono);
  font-size: 1.7rem;
  font-weight: 700;
  line-height: 1;
}

.conf-unit {
  font-size: 1rem;
}

.conf-label {
  font-family: var(--mono);
  font-size: 0.6rem;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 0.1em;
  margin-top: 0.15rem;
}

.result-desc {
  font-family: var(--sans);
  font-size: 0.8rem;
  color: var(--muted);
  line-height: 1.6;
  padding: 0.75rem 0;
}

.result-divider {
  height: 1px;
  background: var(--border);
  margin: 0.75rem 0;
}

.prob-title {
  font-family: var(--mono);
  font-size: 0.6rem;
  font-weight: 500;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--muted);
  margin-bottom: 0.65rem;
}

.prob-list { display: flex; flex-direction: column; gap: 0.4rem; }

.prob-row {
  display: grid;
  grid-template-columns: 80px 1fr 46px;
  align-items: center;
  gap: 0.5rem;
}

.prob-label {
  font-family: var(--mono);
  font-size: 0.65rem;
  white-space: nowrap;
}

.prob-bar-track {
  height: 5px;
  background: var(--border);
  border-radius: 3px;
  overflow: hidden;
}

.prob-bar-fill {
  height: 100%;
  border-radius: 3px;
  transition: width 0.4s ease;
}

.prob-pct {
  font-family: var(--mono);
  font-size: 0.62rem;
  color: var(--muted);
  text-align: right;
}

/* ── gr.Label override (probability chart) ── */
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

.footer-classes {
  font-family: var(--mono);
  font-size: 0.58rem;
  color: var(--muted);
  letter-spacing: 0.06em;
}

.footer-team {
  font-family: var(--mono);
  font-size: 0.58rem;
  color: var(--muted);
  text-align: right;
}

/* ── Scrollbar ── */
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
                        value="#include <iostream>\nint main() {\n    int x = 10;\n    if (x > 0)\n        std::cout << \"Positive\";\n    return 0;\n}",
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
                        visible=False,   # hidden — we show our own bars in the HTML card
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


if __name__ == "__main__":
    print("🚀 Starting API server...")
    print("📍 http://127.0.0.1:5000")
    app.run(debug=True, port=5000, host="0.0.0.0")