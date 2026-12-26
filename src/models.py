"""Model architecture definitions and linear classification head setup."""

import timm
import torch
import torch.nn as nn
from torchvision import models

SUPPORTED_ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]


def replace_linear_head(model, num_classes):
    """Replaces the final classification layer with an appropriately sized linear head."""
    if hasattr(model, "head") and isinstance(getattr(model.head, "fc", None), nn.Linear):
        model.head.fc = nn.Linear(model.head.fc.in_features, num_classes)
        return model.head.fc

    if hasattr(model, "head") and isinstance(model.head, nn.Linear):
        model.head = nn.Linear(model.head.in_features, num_classes)
        return model.head

    if hasattr(model, "classifier"):
        c = model.classifier
        if isinstance(c, nn.Linear):
            model.classifier = nn.Linear(c.in_features, num_classes)
            return model.classifier
        if isinstance(c, (nn.Sequential, list)):
            for i in reversed(range(len(c))):
                if isinstance(c[i], nn.Linear):
                    c[i] = nn.Linear(c[i].in_features, num_classes)
                    return c[i]

    raise ValueError(f"Could not identify classification head for model {type(model).__name__}")


def build_backbone(arch, num_classes, pretrained=True):
    """Builds a backbone architecture and configures its linear classification head.

    Args:
        arch: Architecture identifier ('convnext_tiny', 'swin_t', 'mobilevitv2_100').
        num_classes: Target class count.
        pretrained: Whether to initialize with ImageNet pre-trained weights.

    Returns:
        tuple of (model, head_module)
    """
    if arch == "convnext_tiny":
        weights = models.ConvNeXt_Tiny_Weights.DEFAULT if pretrained else None
        model = models.convnext_tiny(weights=weights)
        head = replace_linear_head(model, num_classes)
    elif arch == "swin_t":
        weights = models.Swin_T_Weights.DEFAULT if pretrained else None
        model = models.swin_t(weights=weights)
        head = replace_linear_head(model, num_classes)
    elif arch == "mobilevitv2_100":
        model = timm.create_model("mobilevitv2_100", pretrained=pretrained, num_classes=num_classes)
        if hasattr(model, "head") and hasattr(model.head, "fc"):
            head = model.head.fc
        elif hasattr(model, "head"):
            head = model.head
        else:
            head = replace_linear_head(model, num_classes)
    else:
        raise ValueError(f"Unsupported architecture: {arch}. Choose from {SUPPORTED_ARCHS}")

    return model, head


def get_parameter_groups(model, head, base_lr, backbone_lr_ratio=0.1):
    """Partitions model parameters into head (base_lr) and backbone (base_lr * ratio)."""
    head_ids = {id(p) for p in head.parameters()}
    backbone_params = [p for p in model.parameters() if p.requires_grad and id(p) not in head_ids]
    head_params = [p for p in head.parameters() if p.requires_grad]

    return [
        {"params": backbone_params, "lr": base_lr * backbone_lr_ratio},
        {"params": head_params, "lr": base_lr},
    ]
