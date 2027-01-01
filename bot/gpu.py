"""Modal ke GPU par chalne wala hissa: Wan 2.2 5B (Apache-2.0) tasveer ko chalti video banata hai.

LongLive-Plug ke do LoRA (Apache-2.0) se 50 ki jagah sirf 4 steps lagte hain.
"""
import re

import modal

WIDTH, HEIGHT, FPS = 704, 1280, 24
BASE = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
LORAS = (("Efficient-Large-Model/LongLive-Plug-Wan2.2-TI2V-5B-few-step", 1.0),
         ("Efficient-Large-Model/LongLive-Plug-Wan2.2-TI2V-5B-cfg", 0.5))
RENAME = {"self_attn.q": "attn1.to_q", "self_attn.k": "attn1.to_k", "self_attn.v": "attn1.to_v",
          "self_attn.o": "attn1.to_out.0", "cross_attn.q": "attn2.to_q", "cross_attn.k": "attn2.to_k",
          "cross_attn.v": "attn2.to_v", "cross_attn.o": "attn2.to_out.0",
          "ffn.0": "ffn.net.0.proj", "ffn.2": "ffn.net.2"}

app = modal.App("horror-reel")
models = modal.Volume.from_name("horror-reel-models", create_if_missing=True)
image = (modal.Image.debian_slim(python_version="3.12")
         .pip_install("torch==2.9.1", "diffusers==0.36.0", "transformers==4.57.3", "accelerate==1.12.0",
                      "huggingface-hub==0.36.0", "safetensors", "sentencepiece", "ftfy",
                      "imageio", "imageio-ffmpeg", "numpy", "Pillow")
         .env({"HF_HOME": "/models", "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True"})
         .add_local_python_source("bot"))


def lora_targets(keys):
    """LoRA ki key -> (diffusers module, 'A' ya 'B')."""
    found = {}
    for key in keys:
        m = re.search(r"blocks\.(\d+)\.((?:self_attn|cross_attn)\.[qkvo]|ffn\.[02])\.lora_([AB])\.", key)
        if not m:
            raise ValueError(f"anjaan LoRA key: {key}")
        found[key] = (f"blocks.{m[1]}.{RENAME[m[2]]}", m[3])
    return found


def merge_lora(transformer, state, strength):
    pairs = {}
    for key, (name, side) in lora_targets(state).items():
        pairs.setdefault(name, {})[side] = state[key]
    for name, pair in pairs.items():  # alpha == rank, isliye scale sirf strength
        weight = transformer.get_submodule(name).weight
        delta = pair["B"].to(weight.device).float() @ pair["A"].to(weight.device).float()
        weight.data = (weight.data.float() + strength * delta).to(weight.dtype)
    return len(pairs)


@app.cls(image=image, gpu="A10", cpu=2, memory=40960, volumes={"/models": models},
         timeout=600, startup_timeout=1500, scaledown_window=20, max_containers=1)
class Animator:
    @modal.enter()
    def load(self):
        import torch
        from diffusers import AutoencoderKLWan, WanImageToVideoPipeline
        from huggingface_hub import hf_hub_download
        from safetensors.torch import load_file

        vae = AutoencoderKLWan.from_pretrained(BASE, subfolder="vae", torch_dtype=torch.float32)
        self.pipe = WanImageToVideoPipeline.from_pretrained(BASE, vae=vae, torch_dtype=torch.bfloat16)
        self.pipe.transformer.to("cuda")
        for repo, strength in LORAS:
            state = load_file(hf_hub_download(repo, "adapter_model.safetensors"))
            print("LoRA:", repo, merge_lora(self.pipe.transformer, state, strength), "modules")
        self.pipe.transformer.to("cpu")
        torch.cuda.empty_cache()
        models.commit()
        self.pipe.enable_model_cpu_offload()  # 24 GB mein fit

    @modal.method()
    def clip(self, picture: bytes, prompt: str, frames: int) -> bytes:
        import io
        import tempfile
        import time

        import torch
        from diffusers.utils import export_to_video
        from PIL import Image, ImageOps

        began = time.time()
        img = ImageOps.fit(Image.open(io.BytesIO(picture)).convert("RGB"), (WIDTH, HEIGHT), Image.LANCZOS)
        args = dict(image=img, prompt=prompt, width=WIDTH, height=HEIGHT, num_frames=frames,
                    num_inference_steps=4, guidance_scale=1.0)
        try:
            video = self.pipe(generator=torch.Generator("cpu").manual_seed(7), **args).frames[0]
        except torch.cuda.OutOfMemoryError:
            torch.cuda.empty_cache()
            self.pipe.vae.enable_tiling()
            video = self.pipe(generator=torch.Generator("cpu").manual_seed(7), **args).frames[0]
        with tempfile.NamedTemporaryFile(suffix=".mp4") as f:
            export_to_video(video, f.name, fps=FPS, quality=9)
            print(f"clip: {frames} frames, {time.time() - began:.0f}s")
            return open(f.name, "rb").read()
