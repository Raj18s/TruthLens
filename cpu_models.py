"""CPU inference for the two bundled checkpoints using NumPy."""
import io
import hashlib
import tempfile
import urllib.request
from contextlib import contextmanager
import json
import pickle
import zipfile
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image
from safetensors.numpy import load_file
from tokenizers import Tokenizer

MODELS = Path(__file__).resolve().parent / "models"


def tensor(storage, offset, shape, stride, requires_grad, hooks):
    if offset or tuple(stride) != tuple(np.empty(shape, dtype="u1").strides):
        raise ValueError("Unsupported checkpoint tensor layout")
    return storage.reshape(shape)


class CheckpointReader(pickle.Unpickler):
    """Read only the tensor and container types in the bundled RoBERTa file."""
    def find_class(self, module, name):
        allowed = {("collections", "OrderedDict"): OrderedDict,
                   ("torch", "FloatStorage"): "<f4", ("torch", "LongStorage"): "<i8",
                   ("torch._utils", "_rebuild_tensor_v2"): tensor}
        return allowed[(module, name)]

    def persistent_load(self, storage):
        kind, dtype, key, _, count = storage
        if kind != "storage" or not key.isdigit():
            raise ValueError("Unsupported storage record")
        return np.frombuffer(self.archive.read("archive/data/" + key), dtype, count=count)


@contextmanager
def weights(kind):
    source, filename, expected = {
        "news": ("hamzab/roberta-fake-news-classification/resolve/648014ea36ff8aff85b6a6ee25e77579c27bcf19", "pytorch_model.bin", "ea9a259f46efa47b223850dcf1a206aa15bcaba3f168e692a49ed025b0170432"),
        "image": ("prithivMLmods/Deep-Fake-Detector-v2-Model/resolve/3a99ae26f52c7ac7c3a53103b6cf3a8b617f7093", "model.safetensors", "88ac0939285009e3700cfc9b9a0912b14b092d200ef0df86efe4f2cf190ea4de"),
    }[kind]
    bundled = MODELS / kind / filename
    if bundled.is_file():
        yield bundled
        return
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / filename
        digest = hashlib.sha256()
        with urllib.request.urlopen(f"https://huggingface.co/{source}/{filename}", timeout=60) as response, path.open("wb") as out:
            while chunk := response.read(1024*1024):
                digest.update(chunk)
                out.write(chunk)
        if digest.hexdigest() != expected:
            raise ValueError("Model integrity check failed")
        yield path


@lru_cache(maxsize=2)
def parameters(kind):
    with weights(kind) as path:
        if kind == "image":
            return load_file(path)
        with zipfile.ZipFile(path) as archive:
            reader = CheckpointReader(io.BytesIO(archive.read("archive/data.pkl")))
            reader.archive = archive
            return reader.load()


@lru_cache(maxsize=1)
def tokenizer():
    tok = Tokenizer.from_file(str(MODELS / "news/tokenizer.json"))
    tok.enable_truncation(max_length=512)
    tok.no_padding()
    return tok


def softmax(x):
    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def score(kind, content):
    w = parameters(kind)
    vision = kind == "image"
    prefix = "vit" if vision else "roberta"
    config = json.loads((MODELS / kind / "config.json").read_text())

    def dense(x, name):
        return x @ w[name + ".weight"].T + w[name + ".bias"]

    def norm(x, name):
        centered = x - x.mean(axis=-1, keepdims=True)
        normalized = centered / np.sqrt((centered**2).mean(axis=-1, keepdims=True) + config["layer_norm_eps"])
        return normalized * w[name + ".weight"] + w[name + ".bias"]

    if vision:
        pixels = np.asarray(content.resize((224, 224), Image.Resampling.BILINEAR), dtype=np.float32) / 127.5 - 1
        patches = pixels.reshape(14, 16, 14, 16, 3).transpose(0, 2, 4, 1, 3).reshape(196, -1)
        proj = "vit.embeddings.patch_embeddings.projection"
        x = patches @ w[proj + ".weight"].reshape(768, -1).T + w[proj + ".bias"]
        x = np.concatenate([w["vit.embeddings.cls_token"][0], x]) + w["vit.embeddings.position_embeddings"][0]
    else:
        ids = np.array(tokenizer().encode(content).ids)
        mask = ids != config["pad_token_id"]
        positions = np.cumsum(mask) * mask + config["pad_token_id"]
        emb = "roberta.embeddings."
        x = w[emb + "word_embeddings.weight"][ids] + w[emb + "position_embeddings.weight"][positions]
        x = norm(x + w[emb + "token_type_embeddings.weight"][0], emb + "LayerNorm")

    heads = config["num_attention_heads"]
    width = config["hidden_size"] // heads
    for i in range(config["num_hidden_layers"]):
        layer = f"{prefix}.encoder.layer.{i}."
        src = norm(x, layer + "layernorm_before") if vision else x
        att = layer + ("attention.attention." if vision else "attention.self.")
        q, k, v = [dense(src, att + part).reshape(len(x), heads, width).transpose(1, 0, 2)
                   for part in ("query", "key", "value")]
        context = softmax(q @ k.transpose(0, 2, 1) / width**0.5) @ v
        x = x + dense(context.transpose(1, 0, 2).reshape(len(x), -1), layer + "attention.output.dense")
        if not vision:
            x = norm(x, layer + "attention.output.LayerNorm")
        src = norm(x, layer + "layernorm_after") if vision else x
        hidden = dense(src, layer + "intermediate.dense")
        # Standard tanh approximation of GELU.
        hidden *= 0.5 * (1 + np.tanh(0.79788456 * (hidden + 0.044715 * hidden**3)))
        x = x + dense(hidden, layer + "output.dense")
        if not vision:
            x = norm(x, layer + "output.LayerNorm")
    if vision:
        return float(softmax(dense(norm(x[0], "vit.layernorm"), "classifier"))[1])
    return float(softmax(dense(np.tanh(dense(x[0], "classifier.dense")), "classifier.out_proj"))[0])
