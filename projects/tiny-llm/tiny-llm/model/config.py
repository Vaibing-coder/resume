"""Model configuration for the tiny character-level language model."""
from dataclasses import asdict, dataclass
from typing import Any, Dict


@dataclass(frozen=True)
class ModelConfig:
    vocab_size: int
    block_size: int = 256
    d_model: int = 128
    n_head: int = 4
    n_layer: int = 4
    dropout: float = 0.1
    bias: bool = True

    def __post_init__(self) -> None:
        if self.vocab_size < 2:
            raise ValueError("vocab_size must be at least 2")
        if self.d_model < 1 or self.block_size < 1 or self.n_head < 1 or self.n_layer < 1:
            raise ValueError("d_model, block_size, n_head, and n_layer must be positive")
        if self.d_model % self.n_head:
            raise ValueError("d_model must be divisible by n_head")
        if not 0 <= self.dropout < 1:
            raise ValueError("dropout must be in [0, 1)")

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, values: Dict[str, Any]) -> "ModelConfig":
        return cls(**values)
