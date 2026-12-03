# DLSS no Linux / DLSS on Linux

**Português** · [English](#english)

O DLSS (super resolução e DLAA) funciona no Linux com placas NVIDIA RTX através do
[sl-ngx](https://github.com/Aurora-Viewer/sl-ngx), uma biblioteca MIT que implementa a interface
pública do NVIDIA Streamline sobre o NVIDIA NGX. No Windows o port usa o Streamline oficial da
NVIDIA, que só existe para Windows (#513). A geração de quadros DLSS-G continua só no Windows; no
Linux a geração de quadros é o FSR 3.

Nada da NVIDIA vem com o port nem está neste repositório: cada jogador baixa o SDK do DLSS da
NVIDIA, aceita a licença dele e compila o sl-ngx para uso próprio.

## Como instalar

Precisa de uma placa NVIDIA RTX (série 20 ou mais nova), do driver proprietário da NVIDIA (o pacote
traz `libnvidia-ngx.so`; testado com o 620.73.04), `g++`, `make`, `git` e os headers do Vulkan.

1. **SDK do DLSS da NVIDIA.** Leia a licença (<https://github.com/NVIDIA/DLSS/blob/main/LICENSE.txt>,
   "NVIDIA RTX SDKs License"). Baixar e usar o SDK significa aceitá-la. Só a parte do Linux (uns 240 MB):

   ```bash
   git clone --filter=blob:none --sparse --depth 1 --branch v310.9.16 \
       https://github.com/NVIDIA/DLSS.git ~/dlss-sdk
   cd ~/dlss-sdk
   git sparse-checkout set --no-cone /include/ /lib/Linux_x86_64/libnvsdk_ngx.a \
       /lib/Linux_x86_64/rel/ /LICENSE.txt
   ```

2. **sl-ngx**, compilado contra o SDK:

   ```bash
   git clone https://github.com/Aurora-Viewer/sl-ngx.git ~/sl-ngx
   cd ~/sl-ngx
   make DLSS_SDK=$HOME/dlss-sdk && make check DLSS_SDK=$HOME/dlss-sdk
   ```

   Opcional: o teste na placa (`PASS` esperado):
   `make tests/smoke-build DLSS_SDK=$HOME/dlss-sdk && tests/smoke $HOME/dlss-sdk/lib/Linux_x86_64/rel`.

3. **A pasta `ngx`.** Copie a biblioteca e o modelo do DLSS para `~/.local/share/sotc-pc/ngx/`
   (a pasta de dados da AppImage). O caminho deve ser só ASCII:

   ```bash
   mkdir -p ~/.local/share/sotc-pc/ngx
   cp ~/sl-ngx/libsl_ngx.so ~/dlss-sdk/lib/Linux_x86_64/rel/libnvidia-ngx-dlss.so.* \
       ~/.local/share/sotc-pc/ngx/
   ```

4. No lançador, **Ampliação → NVIDIA DLSS** e o modo (DLAA, Qualidade, Equilibrado, Desempenho,
   Ultra Desempenho). A opção só aparece no Linux quando a pasta tem `libsl_ngx.so` e
   `libnvidia-ngx-dlss.so.*`. No registro (`~/.local/share/sotc-pc/last_run.log`):

   ```
   SOTC DLSS: sl-ngx loaded from /home/<você>/.local/share/sotc-pc/ngx
   SOTC DLSS: super resolution available (0)
   ```

   No jogo, o medidor de desempenho (**F10**) mostra a ampliação de cada quadro, por exemplo
   `Ampliação: DLSS Quality 1664x936 -> 2560x1440` (em verde). Se o DLSS foi pedido mas não está
   disponível, mostra `FSR 1 …` e, em amarelo, `(DLSS indisponível, veja o registro)`. Com a opção
   **Comparar DLSS com FSR 1 (F9)** do lançador, **F9** alterna os dois durante o jogo.

## Como funciona

- O binário do port (GPL) **não** é ligado ao NGX nem a nada da NVIDIA. O `bb-probe` abre
  `libsl_ngx.so` com `dlopen` só quando o DLSS foi pedido (`SOTC_UPSCALER=dlss`), como faz com as DLLs
  do Streamline no Windows. O código da NVIDIA (o núcleo estático `libnvsdk_ngx.a` e os modelos
  `libnvidia-ngx-dlss.so.*`) fica nessa biblioteca separada, que o jogador compila com o SDK dele.
- Sem o interposer do Streamline, a integração é manual (`eUseManualHooking`): o Vulkan continua com o
  loader do sistema. Antes de `vkCreateDevice`, o port pergunta ao NGX
  (`slSetVulkanInfo` sem device e `slGetFeatureRequirements(kFeatureDLSS)`) quais extensões ele precisa
  e liga-as no device: `VK_NVX_binary_import`, `VK_NVX_image_view_handle`, `VK_KHR_push_descriptor` e
  `descriptorIndexing`. `VK_EXT_buffer_device_address` fica de fora, porque o `bufferDeviceAddress` do
  Vulkan 1.2 já está ligado e os dois juntos são inválidos. Depois de criar o device, `slSetVulkanInfo`
  inicia o NGX nele. O resto (tags, constantes, `slEvaluateFeature`) é o mesmo código do Windows.
- Se a biblioteca não estiver lá, ou se o NGX recusar a placa, o jogo segue com o FSR 1, sem travar,
  e deixa uma linha no registro, por exemplo:
  `SOTC DLSS: .../ngx/libsl_ngx.so not loaded (...), super resolution unavailable (FSR 1)`.
- A placa NVIDIA é detectada no Linux pelo fabricante PCI (`/sys/class/drm/card*/device/vendor`),
  antes do Vulkan.

## Variáveis

| Variável | Valor |
|---|---|
| `SOTC_UPSCALER=dlss` | liga o DLSS (o lançador ajusta) |
| `SOTC_NGX_DIR` | pasta com `libsl_ngx.so` e `libnvidia-ngx-dlss.so.*`. O lançador passa a primeira que encontrar: `SOTC_NGX_DIR`, `~/.local/share/sotc-pc/ngx`, `bin/ngx` ao lado do `bb-probe`. Sem o lançador, o padrão do `bb-probe` é `bin/ngx` |
| `SOTC_DLSSG_LOG=1` / `2` | mensagens do sl-ngx no registro (`2`: detalhadas) |

As outras opções do DLSS (`SOTC_DLSS_PRESET`, `SOTC_DLSS_SHARPEN`, `SOTC_DLSS_COMPARE`…) são as mesmas
do Windows (`docs/sotc/README-SotC.md`).

## Limitações

- Só super resolução e DLAA. A DLSS-G (geração de quadros) precisa de um presentador próprio no
  Linux (o sl-ngx traz um), ainda não integrado.
- O sl-ngx ignora o tag `BiasCurrentColorHint`, que no Windows faz o DLSS favorecer o quadro atual
  no céu. A diferença é pequena.
- O sl-ngx é um projeto novo e só foi testado neste jogo nesta máquina (abaixo).

## Testes

Máquina: CachyOS, Ryzen 7 5700G, RTX 4070 12 GB, driver 620.73.04, monitor 2560x1440. SDK do DLSS
310.9.16 e sl-ngx `9d4aa47`.

- **sl-ngx sozinho:** `make check` passa. Os testes `tests/smoke` de DLSS, Ray Reconstruction, segundo
  device e geração de quadros dão `PASS`.
- **No jogo** (DLSS Quality, saída 2560x1440): o registro mostra `sl-ngx loaded`,
  `super resolution available (0)` e `upscaling 1664x936 -> 2560x1440`. A imagem sai correta e o jogo
  fecha com código 0. A geração de quadros FSR 3 continua funcionando por cima do DLSS.
- **Sem a biblioteca** (`SOTC_NGX_DIR` numa pasta vazia): uma linha no registro, o jogo segue com FSR 1,
  sem travar, e fecha com código 0.
- **Desempenho**: demo de abertura sem controle, 240 s, medido a partir dos 60 s. Build de
  desenvolvimento (sem PGO nem LTO), FSR 3 FG ligado:

  | Ampliação | Render → saída | FPS médio | Mínimo |
  |---|---|---|---|
  | FSR 1 | 2560x1440 → 2560x1440 | 47.2 | 27 |
  | DLSS Quality | 1664x936 → 2560x1440 | 49.1 | 29 |
  | DLAA | 2560x1440 → 2560x1440 | 46.9 | 26 |

  O port é limitado pela CPU (`GpuCommandProcessor`): o DLSS ganha pouco em FPS e serve sobretudo à
  qualidade da imagem (antisserrilhado temporal estável). O DLAA custa quase o mesmo que o FSR 1 nativo.
  Com build PGO + LTO, na mesma hora: DLSS Quality 50.5 FPS, FSR 1 47.6. Os valores absolutos
  dependem da carga da máquina; compare só medições feitas juntas.
- **Medidor F10:** `Upscaler: DLSS Quality 1664x936 -> 2560x1440` em verde, conferido numa captura.

---

## English

DLSS (super resolution and DLAA) works on Linux with NVIDIA RTX cards through
[sl-ngx](https://github.com/Aurora-Viewer/sl-ngx), an MIT library that implements NVIDIA Streamline's
public interface on top of NVIDIA NGX. On Windows the port uses NVIDIA's own Streamline, which
exists for Windows only (#513). DLSS-G frame generation stays Windows only; on Linux frame
generation is FSR 3.

Nothing of NVIDIA's comes with the port or is in this repository: each player downloads NVIDIA's
DLSS SDK, accepts its licence and builds sl-ngx for their own use.

### Setup

You need an NVIDIA RTX card (20 series or newer), NVIDIA's proprietary driver (its package has
`libnvidia-ngx.so`; tested with 620.73.04), `g++`, `make`, `git` and the Vulkan headers.

1. **NVIDIA DLSS SDK.** Read its licence (<https://github.com/NVIDIA/DLSS/blob/main/LICENSE.txt>,
   "NVIDIA RTX SDKs License"); downloading and using the SDK means accepting it. The Linux part only
   (about 240 MB): the `git clone … --sparse` and `git sparse-checkout set …` commands above.
2. **sl-ngx**, built against the SDK: `make DLSS_SDK=$HOME/dlss-sdk && make check DLSS_SDK=$HOME/dlss-sdk`.
   Optional GPU check: `make tests/smoke-build …` then `tests/smoke <SDK>/lib/Linux_x86_64/rel` (prints `PASS`).
3. **The `ngx` folder.** Copy `libsl_ngx.so` and the SDK's `lib/Linux_x86_64/rel/libnvidia-ngx-dlss.so.*`
   to `~/.local/share/sotc-pc/ngx/` (the AppImage's data folder). The path must be ASCII only.
4. In the launcher, **Upscaler → NVIDIA DLSS** and the mode. On Linux the choice appears only when
   that folder has `libsl_ngx.so` and `libnvidia-ngx-dlss.so.*`. The log then says
   `SOTC DLSS: sl-ngx loaded from …` and `SOTC DLSS: super resolution available (0)`. In game, the
   performance overlay (**F10**) shows each frame's upscaler, e.g. `Upscaler: DLSS Quality 1664x936 ->
   2560x1440` (green); when DLSS was asked for but is unavailable it shows `FSR 1 …` and, in yellow,
   `(DLSS unavailable, see the log)`. With the launcher's **Compare DLSS with FSR 1 (F9)**, **F9**
   switches between the two in game.

### How it works

- The port's (GPL) binary does **not** link NGX or anything of NVIDIA's. `bb-probe` opens
  `libsl_ngx.so` with `dlopen` only when DLSS is asked for (`SOTC_UPSCALER=dlss`), as it does with
  Streamline's DLLs on Windows. NVIDIA's code (the static NGX core `libnvsdk_ngx.a` and the
  `libnvidia-ngx-dlss.so.*` models) stays in that separate library, built by the player with their SDK.
- Without Streamline's interposer the integration is manual (`eUseManualHooking`) and Vulkan keeps
  the system loader. Before `vkCreateDevice` the port asks NGX (`slSetVulkanInfo` without a device,
  then `slGetFeatureRequirements(kFeatureDLSS)`) for the extensions it needs and enables them on the
  device: `VK_NVX_binary_import`, `VK_NVX_image_view_handle`, `VK_KHR_push_descriptor` and
  `descriptorIndexing`. `VK_EXT_buffer_device_address` is left out, because Vulkan 1.2's
  `bufferDeviceAddress` is already on and the two together are invalid. After the device is made,
  `slSetVulkanInfo` starts NGX on it. The rest (tags, constants, `slEvaluateFeature`) is the Windows code.
- Without the library, or when NGX refuses the card, the game goes on with FSR 1, without a crash,
  and logs one line (`SOTC DLSS: …/libsl_ngx.so not loaded (…), super resolution unavailable (FSR 1)`).
- On Linux the NVIDIA card is found from the PCI vendor (`/sys/class/drm/card*/device/vendor`),
  before Vulkan.

### Variables

| Variable | Value |
|---|---|
| `SOTC_UPSCALER=dlss` | turns DLSS on (set by the launcher) |
| `SOTC_NGX_DIR` | folder holding `libsl_ngx.so` and `libnvidia-ngx-dlss.so.*`. The launcher passes the first one it finds: `SOTC_NGX_DIR`, `~/.local/share/sotc-pc/ngx`, `bin/ngx` next to `bb-probe`. Without the launcher, `bb-probe` defaults to `bin/ngx` |
| `SOTC_DLSSG_LOG=1` / `2` | sl-ngx's messages in the log (`2`: verbose) |

The other DLSS options (`SOTC_DLSS_PRESET`, `SOTC_DLSS_SHARPEN`, `SOTC_DLSS_COMPARE`…) are the
Windows ones (`docs/sotc/README-SotC.md`).

### Limitations

- Super resolution and DLAA only. DLSS-G (frame generation) needs a presenter of its own on Linux
  (sl-ngx has one), not integrated yet.
- sl-ngx ignores the `BiasCurrentColorHint` tag, which on Windows makes DLSS favour the current frame
  in the sky. The difference is small.
- sl-ngx is a new project, tested only with this game on this machine (below).

### Tests

Machine: CachyOS, Ryzen 7 5700G, RTX 4070 12 GB, driver 620.73.04, 2560x1440 monitor. DLSS SDK
310.9.16, sl-ngx `9d4aa47`.

- **sl-ngx alone:** `make check` passes; `tests/smoke` for DLSS, Ray Reconstruction, a second device and
  frame generation print `PASS`.
- **In game** (DLSS Quality, 2560x1440 output): the log shows `sl-ngx loaded`,
  `super resolution available (0)` and `upscaling 1664x936 -> 2560x1440`. The picture is correct and the
  game exits with code 0. FSR 3 frame generation keeps working on top of DLSS.
- **Without the library** (`SOTC_NGX_DIR` on an empty folder): one log line, the game goes on with FSR 1,
  no crash, exit code 0.
- **Performance**: the opening attract demo with no input, 240 s, measured from 60 s. Development build
  (no PGO or LTO), FSR 3 frame generation on:

  | Upscaler | Render → output | Average FPS | Minimum |
  |---|---|---|---|
  | FSR 1 | 2560x1440 → 2560x1440 | 47.2 | 27 |
  | DLSS Quality | 1664x936 → 2560x1440 | 49.1 | 29 |
  | DLAA | 2560x1440 → 2560x1440 | 46.9 | 26 |

  The port is CPU-bound (`GpuCommandProcessor`): DLSS gains little in FPS and is mostly for image
  quality (stable temporal anti-aliasing). DLAA costs about the same as native FSR 1. With a PGO + LTO
  build, at the same time: DLSS Quality 50.5 FPS, FSR 1 47.6. The absolute values depend on the
  machine's load; compare only runs made together.
- **F10 overlay:** `Upscaler: DLSS Quality 1664x936 -> 2560x1440` in green, checked on a screenshot.
