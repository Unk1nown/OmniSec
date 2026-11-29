"""Decoder Transformer de PulseAI, creado y entrenado localmente."""
import torch
from torch import nn
import torch.nn.functional as F

class PulseTransformer(nn.Module):
    def __init__(self, vocab_size, block_size=96, d_model=96, heads=4, layers=2, dropout=0.0):
        super().__init__()
        self.block_size = block_size
        self.token = nn.Embedding(vocab_size, d_model)
        self.position = nn.Embedding(block_size, d_model)
        self.blocks = nn.ModuleList([
            nn.TransformerEncoderLayer(d_model, heads, d_model * 4, dropout, batch_first=True, norm_first=True)
            for _ in range(layers)
        ])
        self.norm = nn.LayerNorm(d_model)
        self.output = nn.Linear(d_model, vocab_size, bias=False)
        self.output.weight = self.token.weight

    def forward(self, idx, targets=None):
        _, length = idx.shape
        if length > self.block_size:
            raise ValueError('La secuencia supera el contexto del modelo')
        positions = torch.arange(length, device=idx.device)
        x = self.token(idx) + self.position(positions)[None, :, :]
        causal = torch.triu(torch.ones(length, length, device=idx.device), diagonal=1).bool()
        padding = idx.eq(0)
        for block in self.blocks:
            x = block(x, src_mask=causal, src_key_padding_mask=padding)
        logits = self.output(self.norm(x))
        loss = None
        if targets is not None:
            loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), targets.reshape(-1), ignore_index=-100)
        return logits, loss
