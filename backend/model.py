"""
model.py — MSDP Hybrid Defect Classifier
Architecture: CodeBERT (LoRA) + GCN (AST graph) + Cross-Attention Fusion
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import AutoModel
from torch_geometric.nn import GCNConv, global_mean_pool
from peft import get_peft_model, LoraConfig, TaskType

# ─── Hyper-parameters (single source of truth — import from here in app.py) ────
CODEBERT    = "microsoft/codebert-base"
HIDDEN_SIZE = 768   # CodeBERT hidden dim
GNN_HIDDEN  = 256   # GNN hidden / node-feature dim
GNN_LAYERS  = 3
GNN_DROPOUT = 0.2
ATTN_HEADS  = 4     # 768 / 4 = 192 ✓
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


# ─── CodeBERT + LoRA ────────────────────────────────────────────────────────────

class CodeBERTEncoder(nn.Module):
    """CodeBERT with LoRA adapters — returns the [CLS] token embedding."""

    def __init__(self, model_name: str = CODEBERT):
        super().__init__()
        lora_cfg = LoraConfig(
            task_type=TaskType.FEATURE_EXTRACTION,
            r=LORA_RANK,
            lora_alpha=LORA_ALPHA,
            lora_dropout=LORA_DROP,
            target_modules=["query", "value"],
        )
        base = AutoModel.from_pretrained(model_name)
        self.codebert = get_peft_model(base, lora_cfg)

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        out = self.codebert(input_ids=input_ids, attention_mask=attention_mask)
        return out.last_hidden_state[:, 0, :]   # (B, 768)


# ─── GCN Encoder ────────────────────────────────────────────────────────────────

class GNNEncoder(nn.Module):
    """
    Multi-layer GCN over a batched PyG graph.
    Node features:  (total_nodes, GNN_HIDDEN)
    Output:         (B, HIDDEN_SIZE)  via global mean pool
    """

    def __init__(
        self,
        input_dim:  int   = GNN_HIDDEN,
        hidden_dim: int   = GNN_HIDDEN,
        output_dim: int   = HIDDEN_SIZE,
        num_layers: int   = GNN_LAYERS,
        dropout:    float = GNN_DROPOUT,
    ):
        super().__init__()
        self.num_layers = num_layers
        self.convs = nn.ModuleList()
        self.bns   = nn.ModuleList()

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
        return global_mean_pool(x, batch)   # (B, output_dim)


# ─── Cross-Attention Fusion ──────────────────────────────────────────────────────

class CrossAttentionFusion(nn.Module):
    """
    CodeBERT embedding (query) attends to GNN embedding (key/value).
    Residual + LayerNorm + FFN — standard transformer block.
    """

    def __init__(self, hidden_size: int = HIDDEN_SIZE, num_heads: int = ATTN_HEADS, dropout: float = CLF_DROPOUT):
        super().__init__()
        self.cross_attn = nn.MultiheadAttention(
            embed_dim=hidden_size,
            num_heads=num_heads,
            dropout=dropout,
            batch_first=True,
        )
        self.norm1 = nn.LayerNorm(hidden_size)
        self.norm2 = nn.LayerNorm(hidden_size)
        self.ffn = nn.Sequential(
            nn.Linear(hidden_size, hidden_size * 4),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_size * 4, hidden_size),
        )
        self.dropout = nn.Dropout(dropout)

    def forward(self, v_sem: torch.Tensor, v_struct: torch.Tensor) -> torch.Tensor:
        q = v_sem.unsqueeze(1)      # (B, 1, 768)
        k = v_struct.unsqueeze(1)   # (B, 1, 768)
        attn_out, _ = self.cross_attn(query=q, key=k, value=k)
        v = self.norm1(q + self.dropout(attn_out))
        v = self.norm2(v + self.dropout(self.ffn(v)))
        return v.squeeze(1)         # (B, 768)


# ─── Full hybrid model ───────────────────────────────────────────────────────────

class MSDPHybridModel(nn.Module):
    """
    MSDP pipeline:
        code text  →  CodeBERTEncoder  →  v_sem    (B, 768)
        AST graph  →  GNNEncoder       →  v_struct (B, 768)
                             ↓
                   CrossAttentionFusion             (B, 768)
                             ↓
                   MLP classifier                   (B, NUM_CLASSES) logits
    """

    def __init__(self):
        super().__init__()
        self.codebert_encoder = CodeBERTEncoder(CODEBERT)
        self.gnn_encoder      = GNNEncoder(
            input_dim=GNN_HIDDEN, hidden_dim=GNN_HIDDEN,
            output_dim=HIDDEN_SIZE, num_layers=GNN_LAYERS, dropout=GNN_DROPOUT,
        )
        self.fusion = CrossAttentionFusion(
            hidden_size=HIDDEN_SIZE, num_heads=ATTN_HEADS, dropout=CLF_DROPOUT,
        )
        self.classifier = nn.Sequential(
            nn.Linear(HIDDEN_SIZE, CLF_H1), nn.ReLU(), nn.Dropout(CLF_DROPOUT),
            nn.Linear(CLF_H1, CLF_H2),     nn.ReLU(), nn.Dropout(CLF_DROPOUT),
            nn.Linear(CLF_H2, NUM_CLASSES),
        )

    def forward(self, input_ids, attention_mask, graphs):
        v_sem    = self.codebert_encoder(input_ids, attention_mask)
        v_struct = self.gnn_encoder(graphs.x, graphs.edge_index, graphs.batch)
        v_hybrid = self.fusion(v_sem, v_struct)
        return self.classifier(v_hybrid)   # raw logits
