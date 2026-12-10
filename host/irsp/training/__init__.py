"""Training plane (ADR-0011): runs the robot authors' own training stack (mjlab + rsl_rl, Apache-2.0) in its OWN
environment as a subprocess. The host never imports training code. Genuine PPO fine-tuning only; every trained
policy has a TrainingJob record, passes a frozen-suite gate, and is promoted only by a human."""
