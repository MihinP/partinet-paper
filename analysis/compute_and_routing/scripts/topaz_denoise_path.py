#!/usr/bin/env python3
"""`topaz denoise` that actually loads -m checkpoint paths.

Topaz 0.3.11 prints "# Loading model:<path>" but then builds Denoise(args.arch), so a trained
checkpoint is silently replaced by the pretrained unet. This runs the same command with each
-m argument passed to Denoise instead. Run with Topaz's own interpreter:

    <topaz>/topaz/bin/python -I scripts/topaz_denoise_path.py <topaz denoise args>
"""
import sys

import topaz.commands.denoise as cmd
from topaz.denoise import Denoise

args = cmd.add_arguments().parse_args(sys.argv[1:])
models = iter(args.model)
cmd.Denoise = lambda arch, use_cuda, dims=2: Denoise(next(models), use_cuda, dims=dims)
cmd.main(args)
