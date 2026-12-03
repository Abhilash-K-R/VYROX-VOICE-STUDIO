"""
OpenVoice V2 Tone-Color Converter (Pure PyTorch + SciPy/NumPy).
Implements the OpenVoice V2 SynthesizerTrn architecture (PosteriorEncoder,
ResidualCouplingBlock, HiFi-GAN Generator, and ReferenceEncoder) without
requiring external `openvoice` or `librosa` packages.
"""
import os
import json
import math
import threading
import numpy as np
import scipy.signal
import torch
from torch import nn
from torch.nn import functional as F
from torch.nn.utils import weight_norm, remove_weight_norm
from typing import Optional, Tuple


LRELU_SLOPE = 0.1


def _get_padding(kernel_size: int, dilation: int = 1) -> int:
    return int((kernel_size * dilation - dilation) / 2)


def _init_weights(m, mean: float = 0.0, std: float = 0.01):
    classname = m.__class__.__name__
    if classname.find("Conv") != -1:
        m.weight.data.normal_(mean, std)


def _sequence_mask(length: torch.Tensor, max_length: Optional[int] = None) -> torch.Tensor:
    if max_length is None:
        max_length = int(length.max().item())
    x = torch.arange(max_length, dtype=length.dtype, device=length.device)
    return x.unsqueeze(0) < length.unsqueeze(1)


def _fused_add_tanh_sigmoid_multiply(input_a: torch.Tensor, input_b: torch.Tensor, n_channels: torch.Tensor):
    n_ch = int(n_channels[0])
    in_act = input_a + input_b
    t_act = torch.tanh(in_act[:, :n_ch, :])
    s_act = torch.sigmoid(in_act[:, n_ch:, :])
    return t_act * s_act


class WN(nn.Module):
    """WaveNet residual block conditioned on speaker embedding `g`."""

    def __init__(self, hidden_channels: int, kernel_size: int, dilation_rate: int,
                 n_layers: int, gin_channels: int = 0, p_dropout: float = 0.0):
        super().__init__()
        self.hidden_channels = hidden_channels
        self.kernel_size = kernel_size
        self.dilation_rate = dilation_rate
        self.n_layers = n_layers
        self.gin_channels = gin_channels
        self.p_dropout = p_dropout

        self.in_layers = nn.ModuleList()
        self.res_skip_layers = nn.ModuleList()
        self.drop = nn.Dropout(p_dropout)

        if gin_channels != 0:
            self.cond_layer = weight_norm(
                nn.Conv1d(gin_channels, 2 * hidden_channels * n_layers, 1),
                name="weight",
            )

        for i in range(n_layers):
            dilation = dilation_rate ** i
            padding = int((kernel_size * dilation - dilation) / 2)
            in_layer = weight_norm(
                nn.Conv1d(hidden_channels, 2 * hidden_channels, kernel_size, dilation=dilation, padding=padding),
                name="weight",
            )
            self.in_layers.append(in_layer)

            res_skip_channels = hidden_channels if i == n_layers - 1 else 2 * hidden_channels
            res_skip_layer = weight_norm(nn.Conv1d(hidden_channels, res_skip_channels, 1), name="weight")
            self.res_skip_layers.append(res_skip_layer)

    def forward(self, x: torch.Tensor, x_mask: torch.Tensor, g: Optional[torch.Tensor] = None) -> torch.Tensor:
        output = torch.zeros_like(x)
        n_channels_tensor = torch.IntTensor([self.hidden_channels])

        if g is not None:
            g = self.cond_layer(g)

        for i in range(self.n_layers):
            x_in = self.in_layers[i](x)
            if g is not None:
                cond_offset = i * 2 * self.hidden_channels
                g_l = g[:, cond_offset:cond_offset + 2 * self.hidden_channels, :]
            else:
                g_l = torch.zeros_like(x_in)

            acts = _fused_add_tanh_sigmoid_multiply(x_in, g_l, n_channels_tensor)
            acts = self.drop(acts)

            res_skip_acts = self.res_skip_layers[i](acts)
            if i < self.n_layers - 1:
                x = (x + res_skip_acts[:, :self.hidden_channels, :]) * x_mask
                output = output + res_skip_acts[:, self.hidden_channels:, :]
            else:
                output = output + res_skip_acts
        return output * x_mask

    def remove_weight_norm(self):
        if self.gin_channels != 0:
            remove_weight_norm(self.cond_layer)
        for layer in self.in_layers:
            remove_weight_norm(layer)
        for layer in self.res_skip_layers:
            remove_weight_norm(layer)


class PosteriorEncoder(nn.Module):
    def __init__(self, in_channels: int, out_channels: int, hidden_channels: int,
                 kernel_size: int, dilation_rate: int, n_layers: int, gin_channels: int = 0):
        super().__init__()
        self.out_channels = out_channels
        self.pre = nn.Conv1d(in_channels, hidden_channels, 1)
        self.enc = WN(hidden_channels, kernel_size, dilation_rate, n_layers, gin_channels=gin_channels)
        self.proj = nn.Conv1d(hidden_channels, out_channels * 2, 1)

    def forward(self, x: torch.Tensor, x_lengths: torch.Tensor, g: Optional[torch.Tensor] = None, tau: float = 1.0):
        x_mask = torch.unsqueeze(_sequence_mask(x_lengths, x.size(2)), 1).to(x.dtype)
        x = self.pre(x) * x_mask
        x = self.enc(x, x_mask, g=g)
        stats = self.proj(x) * x_mask
        m, logs = torch.split(stats, self.out_channels, dim=1)
        z = (m + torch.randn_like(m) * torch.exp(logs) * tau) * x_mask
        return z, m, logs, x_mask


class Flip(nn.Module):
    def forward(self, x: torch.Tensor, *args, reverse: bool = False, **kwargs):
        x = torch.flip(x, [1])
        if not reverse:
            return x, torch.zeros(x.size(0), dtype=x.dtype, device=x.device)
        return x


class ResidualCouplingLayer(nn.Module):
    def __init__(self, channels: int, hidden_channels: int, kernel_size: int,
                 dilation_rate: int, n_layers: int, p_dropout: float = 0.0,
                 gin_channels: int = 0, mean_only: bool = True):
        super().__init__()
        self.half_channels = channels // 2
        self.mean_only = mean_only
        self.pre = nn.Conv1d(self.half_channels, hidden_channels, 1)
        self.enc = WN(hidden_channels, kernel_size, dilation_rate, n_layers,
                      p_dropout=p_dropout, gin_channels=gin_channels)
        self.post = nn.Conv1d(hidden_channels, self.half_channels * (2 - int(mean_only)), 1)
        self.post.weight.data.zero_()
        self.post.bias.data.zero_()

    def forward(self, x: torch.Tensor, x_mask: torch.Tensor, g: Optional[torch.Tensor] = None, reverse: bool = False):
        x0, x1 = torch.split(x, [self.half_channels] * 2, 1)
        h = self.pre(x0) * x_mask
        h = self.enc(h, x_mask, g=g)
        stats = self.post(h) * x_mask
        if not self.mean_only:
            m, logs = torch.split(stats, [self.half_channels] * 2, 1)
        else:
            m = stats
            logs = torch.zeros_like(m)

        if not reverse:
            x1 = m + x1 * torch.exp(logs) * x_mask
            x = torch.cat([x0, x1], 1)
            logdet = torch.sum(logs, [1, 2])
            return x, logdet
        else:
            x1 = (x1 - m) * torch.exp(-logs) * x_mask
            x = torch.cat([x0, x1], 1)
            return x


class ResidualCouplingBlock(nn.Module):
    def __init__(self, channels: int, hidden_channels: int, kernel_size: int,
                 dilation_rate: int, n_layers: int, n_flows: int = 4, gin_channels: int = 0):
        super().__init__()
        self.flows = nn.ModuleList()
        for _ in range(n_flows):
            self.flows.append(
                ResidualCouplingLayer(channels, hidden_channels, kernel_size, dilation_rate,
                                      n_layers, gin_channels=gin_channels, mean_only=True)
            )
            self.flows.append(Flip())

    def forward(self, x: torch.Tensor, x_mask: torch.Tensor, g: Optional[torch.Tensor] = None, reverse: bool = False):
        if not reverse:
            for flow in self.flows:
                x, _ = flow(x, x_mask, g=g, reverse=reverse)
        else:
            for flow in reversed(self.flows):
                x = flow(x, x_mask, g=g, reverse=reverse)
        return x


class ResBlock1(nn.Module):
    def __init__(self, channels: int, kernel_size: int = 3, dilation: Tuple[int, int, int] = (1, 3, 5)):
        super().__init__()
        self.convs1 = nn.ModuleList([
            weight_norm(nn.Conv1d(channels, channels, kernel_size, 1, dilation=dilation[0], padding=_get_padding(kernel_size, dilation[0]))),
            weight_norm(nn.Conv1d(channels, channels, kernel_size, 1, dilation=dilation[1], padding=_get_padding(kernel_size, dilation[1]))),
            weight_norm(nn.Conv1d(channels, channels, kernel_size, 1, dilation=dilation[2], padding=_get_padding(kernel_size, dilation[2]))),
        ])
        self.convs1.apply(_init_weights)
        self.convs2 = nn.ModuleList([
            weight_norm(nn.Conv1d(channels, channels, kernel_size, 1, dilation=1, padding=_get_padding(kernel_size, 1))),
            weight_norm(nn.Conv1d(channels, channels, kernel_size, 1, dilation=1, padding=_get_padding(kernel_size, 1))),
            weight_norm(nn.Conv1d(channels, channels, kernel_size, 1, dilation=1, padding=_get_padding(kernel_size, 1))),
        ])
        self.convs2.apply(_init_weights)

    def forward(self, x: torch.Tensor, x_mask: Optional[torch.Tensor] = None) -> torch.Tensor:
        for c1, c2 in zip(self.convs1, self.convs2):
            xt = F.leaky_relu(x, LRELU_SLOPE)
            if x_mask is not None:
                xt = xt * x_mask
            xt = c1(xt)
            xt = F.leaky_relu(xt, LRELU_SLOPE)
            if x_mask is not None:
                xt = xt * x_mask
            xt = c2(xt)
            x = xt + x
        if x_mask is not None:
            x = x * x_mask
        return x

    def remove_weight_norm(self):
        for layer in self.convs1:
            remove_weight_norm(layer)
        for layer in self.convs2:
            remove_weight_norm(layer)


class Generator(nn.Module):
    def __init__(self, initial_channel: int, resblock_kernel_sizes, resblock_dilation_sizes,
                 upsample_rates, upsample_initial_channel: int, upsample_kernel_sizes, gin_channels: int = 0):
        super().__init__()
        self.num_kernels = len(resblock_kernel_sizes)
        self.num_upsamples = len(upsample_rates)
        self.conv_pre = nn.Conv1d(initial_channel, upsample_initial_channel, 7, 1, padding=3)

        self.ups = nn.ModuleList()
        for i, (u, k) in enumerate(zip(upsample_rates, upsample_kernel_sizes)):
            self.ups.append(weight_norm(
                nn.ConvTranspose1d(
                    upsample_initial_channel // (2 ** i),
                    upsample_initial_channel // (2 ** (i + 1)),
                    k, u, padding=(k - u) // 2,
                )
            ))

        self.resblocks = nn.ModuleList()
        for i in range(len(self.ups)):
            ch = upsample_initial_channel // (2 ** (i + 1))
            for k, d in zip(resblock_kernel_sizes, resblock_dilation_sizes):
                self.resblocks.append(ResBlock1(ch, k, tuple(d)))

        self.conv_post = nn.Conv1d(ch, 1, 7, 1, padding=3, bias=False)
        self.ups.apply(_init_weights)
        if gin_channels != 0:
            self.cond = nn.Conv1d(gin_channels, upsample_initial_channel, 1)

    def forward(self, x: torch.Tensor, g: Optional[torch.Tensor] = None) -> torch.Tensor:
        x = self.conv_pre(x)
        if g is not None:
            x = x + self.cond(g)
        for i in range(self.num_upsamples):
            x = F.leaky_relu(x, LRELU_SLOPE)
            x = self.ups[i](x)
            xs = None
            for j in range(self.num_kernels):
                if xs is None:
                    xs = self.resblocks[i * self.num_kernels + j](x)
                else:
                    xs = xs + self.resblocks[i * self.num_kernels + j](x)
            x = xs / self.num_kernels
        x = F.leaky_relu(x)
        x = self.conv_post(x)
        return torch.tanh(x)

    def remove_weight_norm(self):
        for layer in self.ups:
            remove_weight_norm(layer)
        for layer in self.resblocks:
            layer.remove_weight_norm()


class ReferenceEncoder(nn.Module):
    """Extracts 256-dim speaker tone-color embedding from linear spectrogram."""

    def __init__(self, spec_channels: int = 513, gin_channels: int = 256, layernorm: bool = True):
        super().__init__()
        self.spec_channels = spec_channels
        self.layernorm = nn.LayerNorm(spec_channels) if layernorm else None
        filters = [spec_channels, 32, 32, 64, 64, 128, 128]
        convs = []
        for i in range(len(filters) - 1):
            in_ch = 1 if i == 0 else filters[i]
            convs.append(
                weight_norm(nn.Conv2d(in_ch, filters[i + 1], kernel_size=3, stride=2, padding=1), name="weight")
            )
        self.convs = nn.ModuleList(convs)
        out_channels = self._calculate_channels(spec_channels, 3, 2, 1, len(filters) - 1)
        self.gru = nn.GRU(input_size=filters[-1] * out_channels, hidden_size=128, batch_first=True)
        self.proj = nn.Linear(128, gin_channels)

    @staticmethod
    def _calculate_channels(L: int, kernel_size: int, stride: int, pad: int, n_convs: int) -> int:
        for _ in range(n_convs):
            L = (L - kernel_size + 2 * pad) // stride + 1
        return L

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        # inputs: [B, spec_channels, T]
        x = inputs.transpose(1, 2)  # [B, T, spec_channels]
        if self.layernorm is not None:
            x = self.layernorm(x)
        x = x.unsqueeze(1)  # [B, 1, T, spec_channels]
        for conv in self.convs:
            x = F.relu(conv(x))
        x = x.transpose(1, 2)  # [B, T', C, F']
        B, T = x.size(0), x.size(1)
        x = x.contiguous().view(B, T, -1)
        self.gru.flatten_parameters()
        _, out = self.gru(x)
        return self.proj(out.squeeze(0))


class SynthesizerTrn(nn.Module):
    """OpenVoice V2 Tone-Color Converter Network."""

    def __init__(self, spec_channels: int, inter_channels: int, hidden_channels: int,
                 resblock_kernel_sizes, resblock_dilation_sizes, upsample_rates,
                 upsample_initial_channel: int, upsample_kernel_sizes, gin_channels: int = 256):
        super().__init__()
        self.dec = Generator(
            inter_channels, resblock_kernel_sizes, resblock_dilation_sizes,
            upsample_rates, upsample_initial_channel, upsample_kernel_sizes,
            gin_channels=gin_channels,
        )
        self.enc_q = PosteriorEncoder(
            spec_channels, inter_channels, hidden_channels, 5, 1, 16, gin_channels=gin_channels
        )
        self.flow = ResidualCouplingBlock(
            inter_channels, hidden_channels, 5, 1, 4, gin_channels=gin_channels
        )
        self.ref_enc = ReferenceEncoder(spec_channels, gin_channels, layernorm=True)

    @torch.no_grad()
    def extract_se(self, y_spec: torch.Tensor) -> torch.Tensor:
        return self.ref_enc(y_spec).unsqueeze(-1)

    @torch.no_grad()
    def voice_conversion(self, y: torch.Tensor, y_lengths: torch.Tensor,
                         sid_src: torch.Tensor, sid_tgt: torch.Tensor, tau: float = 0.3) -> torch.Tensor:
        z, m_q, logs_q, y_mask = self.enc_q(y, y_lengths, g=sid_src, tau=tau)
        z_p = self.flow(z, y_mask, g=sid_src)
        z_hat = self.flow(z_p, y_mask, g=sid_tgt, reverse=True)
        o_hat = self.dec(z_hat * y_mask, g=sid_tgt)
        return o_hat


class OpenVoiceV2Converter:
    """High-level CPU wrapper for OpenVoice V2 speaker embedding extraction & tone-color conversion."""

    TARGET_SR = 22050
    N_FFT = 1024
    HOP_LENGTH = 256
    WIN_LENGTH = 1024

    def __init__(self, model_dir: str):
        self.model_dir = os.path.abspath(model_dir)
        self.config_path = os.path.join(self.model_dir, "config.json")
        self.ckpt_path = os.path.join(self.model_dir, "checkpoint.pth")
        self._model: Optional[SynthesizerTrn] = None
        self._lock = threading.Lock()
        self._hann_window = torch.hann_window(self.WIN_LENGTH)
        self.model_sample_rate: int = self.TARGET_SR

    def is_available(self) -> bool:
        return (
            os.path.exists(self.config_path)
            and os.path.exists(self.ckpt_path)
            and os.path.getsize(self.ckpt_path) > 10_000_000
        )

    def load_model(self) -> SynthesizerTrn:
        with self._lock:
            if self._model is not None:
                return self._model
            if not self.is_available():
                raise FileNotFoundError(
                    f"OpenVoice V2 converter weights not found in {self.model_dir}. "
                    "Click 'Download OpenVoice V2' in Voice Clone or run scripts/download_models.py."
                )

            with open(self.config_path, "r", encoding="utf-8") as f:
                hps = json.load(f)

            m_cfg = hps["model"]
            d_cfg = hps["data"]
            model_sr = int(d_cfg["sampling_rate"])
            assert model_sr == 22050, f"Expected OpenVoice V2 sampling_rate=22050, got {model_sr}"
            self.model_sample_rate = model_sr
            spec_channels = d_cfg["filter_length"] // 2 + 1

            model = SynthesizerTrn(
                spec_channels=spec_channels,
                inter_channels=m_cfg["inter_channels"],
                hidden_channels=m_cfg["hidden_channels"],
                resblock_kernel_sizes=m_cfg["resblock_kernel_sizes"],
                resblock_dilation_sizes=m_cfg["resblock_dilation_sizes"],
                upsample_rates=m_cfg["upsample_rates"],
                upsample_initial_channel=m_cfg["upsample_initial_channel"],
                upsample_kernel_sizes=m_cfg["upsample_kernel_sizes"],
                gin_channels=m_cfg["gin_channels"],
            )
            ckpt = torch.load(self.ckpt_path, map_location="cpu", weights_only=True)
            sd = ckpt.get("model", ckpt)
            model.load_state_dict(sd, strict=True)
            model.eval()
            self._model = model
            return self._model

    def _compute_spectrogram(self, audio_22k: np.ndarray) -> torch.Tensor:
        y = torch.from_numpy(audio_22k.astype(np.float32)).unsqueeze(0)
        pad = int((self.N_FFT - self.HOP_LENGTH) / 2)
        y = F.pad(y.unsqueeze(1), (pad, pad), mode="reflect").squeeze(1)
        spec = torch.stft(
            y,
            self.N_FFT,
            hop_length=self.HOP_LENGTH,
            win_length=self.WIN_LENGTH,
            window=self._hann_window,
            center=False,
            pad_mode="reflect",
            normalized=False,
            onesided=True,
            return_complex=True,
        )
        mag = torch.sqrt(spec.real.pow(2) + spec.imag.pow(2) + 1e-6)
        return mag  # [1, 513, T]

    @staticmethod
    def resample_audio(audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
        if orig_sr == target_sr or len(audio) == 0:
            return audio.astype(np.float32)
        gcd = math.gcd(int(orig_sr), int(target_sr))
        up = int(target_sr) // gcd
        down = int(orig_sr) // gcd
        return scipy.signal.resample_poly(audio, up, down).astype(np.float32)

    @torch.no_grad()
    def extract_speaker_embedding(self, audio: np.ndarray, sample_rate: int) -> np.ndarray:
        """
        Extracts a 256-dim OpenVoice V2 speaker embedding (shape [1, 256, 1]) from mono audio.
        Slices into overlapping 8s windows (4s hop) and averages with a plain mean (no L2 norm).
        """
        model = self.load_model()
        audio_22k = self.resample_audio(audio, sample_rate, self.model_sample_rate)
        win_len = self.model_sample_rate * 8
        hop_len = self.model_sample_rate * 4
        min_len = self.model_sample_rate * 2
        segs = []
        if len(audio_22k) <= win_len:
            segs = [audio_22k]
        else:
            for i in range(0, len(audio_22k), hop_len):
                seg = audio_22k[i:i + win_len]
                if len(seg) >= min_len:
                    segs.append(seg)
                if i + win_len >= len(audio_22k):
                    break
            if not segs:
                segs = [audio_22k]

        embs = []
        for seg in segs:
            spec = self._compute_spectrogram(seg)
            embs.append(model.extract_se(spec).cpu().numpy())
        return np.mean(np.stack(embs, axis=0), axis=0).astype(np.float32)

    @torch.no_grad()
    def convert_tone_color(
        self,
        source_audio: np.ndarray,
        source_sr: int,
        target_se: np.ndarray,
        src_se: Optional[np.ndarray] = None,
        tau: float = 0.3,
    ) -> np.ndarray:
        """
        Converts `source_audio` (at `source_sr`) to match `target_se` speaker tone color
        using `src_se` (or extracting `src_se` if None) and explicit `tau`,
        returning float32 audio resampled back to `source_sr`.
        """
        if len(source_audio) < 512:
            return source_audio
        model = self.load_model()
        src_22k = self.resample_audio(source_audio, source_sr, self.model_sample_rate)
        spec = self._compute_spectrogram(src_22k)
        spec_len = torch.LongTensor([spec.size(-1)])
        if src_se is not None:
            src_se_t = torch.from_numpy(src_se.astype(np.float32))
            if src_se_t.ndim == 2:
                src_se_t = src_se_t.unsqueeze(-1)
        else:
            src_se_t = model.extract_se(spec)
        tgt_se_t = torch.from_numpy(target_se.astype(np.float32))
        if tgt_se_t.ndim == 2:
            tgt_se_t = tgt_se_t.unsqueeze(-1)
        out_22k = model.voice_conversion(spec, spec_len, src_se_t, tgt_se_t, tau=float(tau))
        out_np = out_22k.squeeze().cpu().numpy().astype(np.float32)
        return self.resample_audio(out_np, self.model_sample_rate, source_sr)
