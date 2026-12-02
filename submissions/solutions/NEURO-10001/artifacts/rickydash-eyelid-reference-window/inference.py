"""CPU evaluation of each published held-out fold from its original Torch7 parameters."""
import numpy as np
import torch
import torch.nn.functional as F


def tensor(array):
    return torch.from_numpy(np.ascontiguousarray(array))


def feature_block(x, layers):
    conv, _, norm = layers[:3]
    weight = tensor(conv.weight[:, :, 0, :])
    y = F.relu(F.conv1d(x, weight, tensor(conv.bias), padding=weight.shape[-1] // 2))
    return F.batch_norm(
        y, tensor(norm.running_mean), tensor(norm.running_var),
        tensor(norm.weight), tensor(norm.bias), training=False, eps=norm.eps,
    )


def linear(x, layer):
    return F.linear(x, tensor(layer.weight), tensor(layer.bias))


def evaluate(inputs, network):
    features, spatial_dropout, heads, mix, output = network.modules
    first, _, second = features.modules
    x = torch.cat([inputs, feature_block(inputs, first.modules[1].modules)], dim=1)
    x = F.max_pool1d(x, 3, stride=3)
    x = torch.cat([x, feature_block(x, second.modules[1].modules)], dim=1)
    # Torch7 SpatialDropout scales by 1-p at evaluation. Its v2 ordinary Dropout is identity.
    assert not spatial_dropout.train and not spatial_dropout.stochastic_inference
    x = x * (1 - spatial_dropout.p)
    pooled = []
    for branch in heads.modules:
        parts = branch.modules
        y = feature_block(x, parts)
        pool = parts[3]
        assert not parts[-1].train and parts[-1].v2
        if pool.torch_typename() == b"nn.Mean":
            pooled.append(y.mean(dim=2))
        else:
            assert pool.torch_typename() == b"nn.SigmoidPooling"
            length = y.shape[-1]
            frame = torch.arange(1, length + 1, dtype=y.dtype)
            w = torch.sigmoid(pool.s * (frame - (length - pool.t0)))
            pooled.append((y * (w / w.sum())).sum(dim=2))
    shared = F.relu(linear(torch.cat(pooled, dim=1), mix.mix_module.modules[1]))
    margins = []
    for j, head in enumerate(output.modules):
        assert not head.modules[0].train and head.modules[0].v2
        private = F.relu(linear(pooled[j], mix.solo_module[j].modules[0]))
        logits = linear(torch.cat([private, shared], dim=1), head.modules[1])
        margins.append(logits[:, 1] - logits[:, 0])
    return torch.stack(margins, dim=1)


@torch.inference_mode()
def session_predictions(session, network, mean, batch=16):
    frames = session.frames[session.use]
    margins = []
    for start in range(0, len(frames), batch):
        x = np.stack([session.eyes[f - 1800:f].T for f in frames[start:start + batch]])
        margins.append(evaluate(tensor(x - mean), network).numpy())
    return np.concatenate(margins)
