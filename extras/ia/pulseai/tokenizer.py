"""Tokenizador propio por palabras y signos de puntuación.

No usa vocabularios ni modelos descargados: el vocabulario se crea solo con los
diálogos de PulseAI durante el entrenamiento.
"""
import json
import re

class WordTokenizer:
    special = ['<pad>', '<unk>', '<bos>', '<human>', '<assistant>', '<eos>']
    pattern = re.compile(r"<[a-z_]+>|[\wÀ-ÿ]+|[^\w\s]", re.UNICODE)
    domain_pattern = re.compile(r"\b(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}\b")

    def __init__(self, texts=None, vocab=None):
        if vocab is None:
            words = set()
            for text in texts or []:
                words.update(self.tokens(text))
            vocab = self.special + sorted(word for word in words if word not in self.special)
        self.itos = vocab
        self.stoi = {token: i for i, token in enumerate(vocab)}
        self.pad_id = self.stoi['<pad>']; self.unk_id = self.stoi['<unk>']
        self.bos_id = self.stoi['<bos>']; self.human_id = self.stoi['<human>']
        self.assistant_id = self.stoi['<assistant>']; self.eos_id = self.stoi['<eos>']

    @classmethod
    def tokens(cls, text):
        normalized = cls.domain_pattern.sub(' <domain> ', text.strip())
        return cls.pattern.findall(normalized)

    def encode(self, text):
        return [self.stoi.get(token, self.unk_id) for token in self.tokens(text)]

    def decode(self, ids):
        pieces = []
        no_before = {'.', ',', '!', '?', ':', ';', ')', ']', '}', '…'}
        no_after = {'¿', '¡', '(', '[', '{'}
        for idx in ids:
            if idx < 0 or idx >= len(self.itos):
                continue
            token = self.itos[idx]
            if token in self.special:
                continue
            if not pieces or token in no_before or pieces[-1] in no_after:
                pieces.append(token)
            else:
                pieces.extend([' ', token])
        return ''.join(pieces).strip()

    def save(self, path):
        with open(path, 'w', encoding='utf8') as handle:
            json.dump(self.itos, handle, ensure_ascii=False)

    @classmethod
    def load(cls, path):
        with open(path, encoding='utf8') as handle:
            return cls(vocab=json.load(handle))
